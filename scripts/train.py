"""PPO trainen op een curriculumtaak.

Draai:
    python scripts/train.py --task B.001 --seeds 0 1 2 --total-steps 2000000
    python scripts/train.py --smoke                    # korte lus, geen claim

Elke run schrijft een map volgens rl-experiment/SKILL.md §4: config.json met
alle hyperparameters én de commit-hash, metrics.csv per iteratie, en een
README.md-stub waar de conclusie in moet. Zonder die drie is een resultaat
over drie weken niet meer te reconstrueren.

`--out` staat default op experiments/runs/ -- die map is uitgesloten van de
OneDrive-sync (docs/WORKFLOW.md), dus checkpoints gaan niet de cloud in.
"""

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from dataclasses import fields
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import torch

from factosim.agents import RandomAgent, ScriptedAgent
from factosim.sim import Config
from factosim.tasks import ORE_PATCH, TASKS, make
from factosim.train.ppo import PPOConfig, config_dict, evaluate, train

ROOT = Path(__file__).resolve().parents[1]


def git_hash():
    """De commit-hash hoort in de config. Een run zonder anker in de
    geschiedenis is niet te reproduceren (DEC-11)."""
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                             capture_output=True, text=True, timeout=10)
        h = out.stdout.strip()
        dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"],
                               capture_output=True, text=True, timeout=10)
        return f"{h}{'+dirty' if dirty.stdout.strip() else ''}" if h else "onbekend"
    except (OSError, subprocess.SubprocessError):
        return "onbekend"


def build_env(task, n_envs, seed):
    return make(task, Config(n_envs=n_envs, height=12, width=12,
                             ore_patch=ORE_PATCH, seed=seed))


def baselines(task, n_envs, seed, device, episodes=8):
    """Vloer en plafond, met dezelfde evaluatiefunctie als de policy zelf."""
    env = build_env(task, n_envs, seed)
    rnd = evaluate(env, RandomAgent(env, seed=seed), episodes, device)
    env = build_env(task, n_envs, seed)
    scr = evaluate(env, ScriptedAgent(env), episodes, device)
    return {"random": rnd, "scripted": scr}


def default_ckpt_root():
    """Waar de gewichten standaard landen: buiten OneDrive én buiten git.

    Een checkpoint is ~76 MB en er zijn er drie per run. Die horen niet in de
    cloud te synchroniseren en al helemaal niet in de geschiedenis. De
    administratie eromheen -- `config.json`, `metrics.csv`, de README -- is
    een paar kB en reist juist wél mee, zodat een resultaat op de andere
    machine terug te vinden is (Q12).

    Kwijtraken van gewichten kost rekentijd, geen kennis: `config.json`
    bevat de seed, de hyperparameters en de commit-hash. Bit-identiek
    reproduceren doet het niet -- op de GPU is torch standaard niet
    deterministisch -- maar hertrainen kan altijd.
    """
    basis = os.environ.get("LOCALAPPDATA") or Path.home() / ".cache"
    return Path(basis) / "factosim" / "checkpoints"


def laad_init(pad, seed):
    """Startgewichten voor een warm start.

    `pad` mag naar één checkpoint wijzen, of naar een runmap -- dan pakt hij
    `seed<n>/checkpoint.pt` van dezelfde seed. Zo blijft
    `--init experiments/runs/<vorige-trede>` genoeg voor drie seeds.
    """
    p = Path(pad)
    if p.is_dir():
        kandidaat = p / f"seed{seed}" / "checkpoint.pt"
        if not kandidaat.exists():
            # Wijst hij naar de ADMINISTRATIE van een run, dan staat daar een
            # `checkpoint.txt` met het pad naar de gewichten (die elders staan).
            wijzer = p / f"seed{seed}" / "checkpoint.txt"
            if wijzer.exists():
                kandidaat = Path(wijzer.read_text(encoding="utf-8").strip())
        if not kandidaat.exists():
            raise SystemExit(
                f"--init {p}: geen seed{seed}/checkpoint.pt en geen "
                f"checkpoint.txt die ernaar wijst. Geef het pad naar de "
                f"gewichten, of de runmap waar dat in staat.")
        p = kandidaat
    if not p.exists():
        raise SystemExit(f"--init: {p} bestaat niet")

    ckpt = torch.load(p, map_location="cpu", weights_only=False)
    return ckpt["model"], {"pad": str(p), "taak": ckpt.get("task"),
                           "seed": ckpt.get("seed")}


def run_one(args, seed, out_dir, device):
    env = build_env(args.task, args.n_envs, seed)
    cfg = PPOConfig(total_steps=args.total_steps, num_steps=args.num_steps,
                    lr=args.lr, ent_coef=args.ent_coef, gamma=args.gamma,
                    num_minibatches=args.num_minibatches,
                    update_epochs=args.update_epochs, policy_seed=seed)

    init_state, init_info = (None, None)
    if args.init:
        init_state, init_info = laad_init(args.init, seed)
        print(f"[seed {seed}] warm start vanaf {init_info['pad']} "
              f"(taak {init_info['taak']}, seed {init_info['seed']})")

    seed_dir = out_dir / f"seed{seed}"
    seed_dir.mkdir(parents=True, exist_ok=True)
    ckpt_dir = args.ckpt_dir / f"seed{seed}"
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    csv_path = seed_dir / "metrics.csv"
    fh = csv_path.open("w", newline="", encoding="utf-8")
    writer, t0 = None, time.perf_counter()

    def log(m):
        nonlocal writer
        if writer is None:
            writer = csv.DictWriter(fh, fieldnames=list(m))
            writer.writeheader()
        writer.writerow(m)
        fh.flush()
        if m["iteration"] % args.log_every == 0 or m["iteration"] == 1:
            sps = m["global_step"] / (time.perf_counter() - t0)
            print(f"  it {m['iteration']:4d}  step {m['global_step']:>9,}  "
                  f"frac_nonzero {m['frac_nonzero']:.4f}  "
                  f"reward {m['mean_reward']:7.3f}  "
                  f"entropy {m['entropy']:5.2f}  "
                  f"illegal {m['illegal_rate']:.3f}  "
                  f"{sps:,.0f} steps/s")

    print(f"[seed {seed}] trainen op {args.task}, {args.total_steps:,} env-steps")
    net, history = train(env, cfg, device=device, on_iteration=log,
                         init_state=init_state)
    fh.close()

    ckpt_pad = ckpt_dir / "checkpoint.pt"
    torch.save({"model": net.state_dict(), "ppo_config": config_dict(cfg),
                "task": args.task, "seed": seed, "init": init_info},
               ckpt_pad)
    # De administratie wijst naar de gewichten, zodat een run op de andere
    # machine te volgen is ook al staat het bestand daar niet.
    (seed_dir / "checkpoint.txt").write_text(str(ckpt_pad), encoding="utf-8")

    eval_env = build_env(args.task, args.n_envs, seed + 10_000)
    final = {"sampled": evaluate(eval_env, net, args.eval_episodes, device),
             "greedy": evaluate(eval_env, net, args.eval_episodes, device,
                                greedy=True)}
    print(f"[seed {seed}] eval  sampled frac_nonzero "
          f"{final['sampled']['frac_nonzero']:.4f}  "
          f"greedy {final['greedy']['frac_nonzero']:.4f}")
    return {"seed": seed, "config": config_dict(cfg), "final_eval": final,
            "init": init_info,
            "last_iteration": history[-1] if history else None}


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--task", default="B.001", choices=sorted(TASKS))
    p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2],
                   help="minstens 3 -- een seed is een anekdote")
    p.add_argument("--n-envs", type=int, default=512)
    p.add_argument("--total-steps", type=int, default=2_000_000)
    p.add_argument("--num-steps", type=int, default=0,
                   help="rollout-lengte; 0 = precies een episode")
    p.add_argument("--lr", type=float, default=2.5e-4)
    p.add_argument("--gamma", type=float, default=0.99)
    p.add_argument("--ent-coef", type=float, default=0.01)
    p.add_argument("--num-minibatches", type=int, default=4)
    p.add_argument("--update-epochs", type=int, default=4)
    p.add_argument("--eval-episodes", type=int, default=8)
    p.add_argument("--log-every", type=int, default=10)
    p.add_argument("--out", default=str(ROOT / "experiments" / "runs"),
                   help="administratie: config.json, metrics.csv, README. "
                        "Klein en gecommit, dus die reist mee")
    p.add_argument("--ckpt-out", default=None, metavar="MAP",
                   help="waar de gewichten landen. Default: "
                        "%LOCALAPPDATA%/factosim/checkpoints -- buiten "
                        "OneDrive en buiten git, want ze zijn groot")
    p.add_argument("--name", default=None,
                   help="mapnaam; default is datum-tijd-trede")
    p.add_argument("--init", default=None, metavar="PAD",
                   help="warm start: checkpoint.pt, of een runmap waarin "
                        "seed<n>/checkpoint.pt staat. Zonder dit begint elke "
                        "run met een leeg geheugen")
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--smoke", action="store_true",
                   help="korte lus om te zien dat alles draait -- geen leerclaim")
    args = p.parse_args()

    if args.smoke:
        args.total_steps, args.seeds = 50_000, [0]
        args.n_envs, args.eval_episodes, args.log_every = 256, 2, 1

    # Mét tijd in de naam. Zonder overschreef een tweede run van dezelfde
    # trede op dezelfde dag de checkpoints van de eerste, terwijl de README
    # bleef staan -- nieuwe cijfers onder een oude conclusie.
    name = args.name or f"{time.strftime('%Y-%m-%d-%H%M')}-{args.task}" + \
                        ("-smoke" if args.smoke else "")
    out_dir = Path(args.out) / name
    if out_dir.exists() and any(out_dir.iterdir()):
        raise SystemExit(
            f"{out_dir} bestaat al en is niet leeg. Geef --name een andere "
            f"waarde; een run mag nooit stilletjes over een andere heen.")
    out_dir.mkdir(parents=True, exist_ok=True)

    args.ckpt_dir = Path(args.ckpt_out or default_ckpt_root()) / name
    args.ckpt_dir.mkdir(parents=True, exist_ok=True)

    print(f"device   {args.device}"
          + (f" ({torch.cuda.get_device_name(0)})" if args.device == "cuda" else ""))
    print(f"out      {out_dir}          (administratie, reist mee)")
    print(f"gewichten {args.ckpt_dir}   (groot, blijft lokaal)")
    print("baselines meten...")
    base = baselines(args.task, args.n_envs, args.seeds[0], args.device)
    print(f"  random   frac_nonzero {base['random']['frac_nonzero']:.4f}")
    print(f"  scripted frac_nonzero {base['scripted']['frac_nonzero']:.4f}")

    results = [run_one(args, s, out_dir, args.device) for s in args.seeds]

    fn = [r["final_eval"]["sampled"]["frac_nonzero"] for r in results]
    summary = {
        "task": args.task, "seeds": args.seeds, "n_envs": args.n_envs,
        "total_steps": args.total_steps, "device": args.device,
        "git_hash": git_hash(), "smoke": args.smoke,
        "env_config": {f.name: getattr(build_env(args.task, args.n_envs, 0).cfg,
                                       f.name) for f in fields(Config)},
        "env_params": {"build_steps": build_env(args.task, args.n_envs, 0).build_steps,
                       "ticks_per_step": build_env(args.task, args.n_envs, 0).ticks_per_step,
                       "settle_ticks": build_env(args.task, args.n_envs, 0).settle_ticks,
                       "first_item_bonus": build_env(args.task, args.n_envs, 0).first_item_bonus,
                       "illegal_penalty": build_env(args.task, args.n_envs, 0).illegal_penalty},
        "baselines": base, "runs": results,
        "frac_nonzero_mean": float(np.mean(fn)),
        "frac_nonzero_std": float(np.std(fn)),
    }
    (out_dir / "config.json").write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8")

    readme = out_dir / "README.md"
    if not readme.exists():
        readme.write_text(_readme_stub(args, base, fn), encoding="utf-8")

    print(f"\nfrac_nonzero over {len(fn)} seeds: "
          f"{np.mean(fn):.4f} ± {np.std(fn):.4f}   "
          f"(random {base['random']['frac_nonzero']:.4f}, "
          f"scripted {base['scripted']['frac_nonzero']:.4f})")
    print(f"resultaat in {out_dir}")


def _readme_stub(args, base, fn):
    return f"""# {args.task} — PPO

**Hypothese:** <één zin, falsifieerbaar, met een getal>

**Baseline:** random frac_nonzero {base['random']['frac_nonzero']:.4f},
scripted (bovengrens) {base['scripted']['frac_nonzero']:.4f}

**Opzet:** {len(args.seeds)} seeds {args.seeds}, {args.n_envs} envs,
{args.total_steps:,} env-steps per seed. Hyperparameters in `config.json`.

**Uitkomst:** frac_nonzero {np.mean(fn):.4f} ± {np.std(fn):.4f}

**Conclusie:** <bevestigd of verworpen, en wat de volgende vraag is>

**Vervolg:** regel in `docs/FINDINGS.md` §F5, entry in `.context/JOURNAL.md`.
"""


if __name__ == "__main__":
    main()
