"""Q9 — heeft de B.001-policy een coördinaat geleerd of het concept "vul het gat"?

De vraag komt uit `docs/CURRICULUM.md` §Beperkingen: elke wereld in B.001 is
identiek en het gat zit altijd op (7,5). Een policy die B.001 oplost kan dus
net zo goed *"leg een belt op (7,5)"* hebben geleerd als *"zoek het gat"* —
en een gememoriseerde coördinaat draagt nergens naartoe. Dat is de meest
waarschijnlijke oorzaak als transfer naar een volgende trede straks tegenvalt.

**De meting.** Dezelfde taak, alleen het gat verschuift over de belt
(x = 2..7). De policy is nooit iets anders dan x = 5 tegengekomen.

- concept geleerd -> `frac_nonzero` blijft hoog op elke x
- coördinaat geleerd -> hoog op x = 5, ingezakt op de rest

`x = 5` is de controle: daar hoort het oude resultaat terug te komen. Komt
dat er niet uit, dan meet dit script iets anders dan het denkt.

Scripted en random lopen mee als plafond en vloer *per gap-positie*. Zonder
die twee is een lage score niet te onderscheiden van een gap die gewoon
moeilijker is — de tegel naast de drill is niet vanzelf even makkelijk als
een tegel in het midden.

    python scripts/q9_gap.py
    python scripts/q9_gap.py --run experiments/runs/<andere-run>
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import torch

from factosim.agents import RandomAgent, ScriptedAgent
from factosim.sim import Config
from factosim.tasks import ORE_PATCH, make
from factosim.train.ppo import ActorCritic, PPOConfig, evaluate

ROOT = Path(__file__).resolve().parents[1]
GAPS = range(2, 8)          # de belt loopt van x=2 t/m x=7 (tasks._base_line)
GETRAIND_OP = 5


def build_env(gap, n_envs, seed):
    return make("B.001", Config(n_envs=n_envs, height=12, width=12,
                                 ore_patch=ORE_PATCH, seed=seed), gap=gap)


def load_policy(pad, env, device):
    ckpt = torch.load(pad, map_location="cpu", weights_only=False)
    if ckpt.get("formaat") != "v2":
        raise SystemExit(
            f"{pad} is geen v2-checkpoint; draai eerst factosim.train.migrate")
    cfg = PPOConfig(**ckpt["ppo_config"])
    net = ActorCritic(env.n_channels, env.n_actions, env.cfg.height,
                      env.cfg.width, tuple(cfg.channels)).to(device)
    net.load_state_dict(ckpt["model"])
    net.eval()
    return net


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--run", default="experiments/runs/2026-08-05-t1_gap")
    p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--n-envs", type=int, default=512)
    p.add_argument("--episodes", type=int, default=8)
    p.add_argument("--eval-seed", type=int, default=10_000)
    p.add_argument("--device", default="cuda" if torch.cuda.is_available()
                   else "cpu")
    a = p.parse_args()

    run = ROOT / a.run
    print(f"Q9 · {run.name} · seeds {a.seeds} · {a.n_envs} envs × "
          f"{a.episodes} episodes · {a.device}\n")

    rijen = []
    for gap in GAPS:
        # ScriptedAgent leest elke stap `self.env.sim.ent`, dus hij MOET de
        # env-instantie krijgen die evaluate() ook stapt. Geef je hem een
        # tweede, identiek gebouwde env, dan kijkt hij naar een wereld die
        # nooit beweegt en scoort het plafond stil nul.
        env = build_env(gap, a.n_envs, a.eval_seed)
        scripted = evaluate(env, ScriptedAgent(env), a.episodes,
                            a.device)["frac_nonzero"]

        env = build_env(gap, a.n_envs, a.eval_seed)
        rnd = evaluate(env, RandomAgent(env, seed=a.eval_seed), a.episodes,
                       a.device)["frac_nonzero"]

        per_seed = []
        for s in a.seeds:
            env = build_env(gap, a.n_envs, a.eval_seed)
            net = load_policy(run / f"seed{s}/checkpoint-v2.pt", env, a.device)
            per_seed.append(evaluate(env, net, a.episodes, a.device,
                                     greedy=True)["frac_nonzero"])
        rijen.append((gap, float(np.mean(per_seed)), float(np.std(per_seed)),
                      per_seed, scripted, rnd))

    print(f"{'gap':>5} {'policy (greedy)':>22} {'scripted':>10} {'random':>10}")
    for gap, gem, sd, per_seed, scripted, rnd in rijen:
        merk = "  <- getraind op deze" if gap == GETRAIND_OP else ""
        print(f"{f'(7,{gap})':>5} {f'{gem:.4f} ± {sd:.4f}':>22} "
              f"{scripted:>10.4f} {rnd:>10.4f}{merk}")
        print(f"{'':>5} {'  ' + ' '.join(f'{v:.3f}' for v in per_seed):>22}")

    getraind = next(r for r in rijen if r[0] == GETRAIND_OP)
    andere = [r[1] for r in rijen if r[0] != GETRAIND_OP]
    print(f"\ngetraind op (7,{GETRAIND_OP}): {getraind[1]:.4f}   "
          f"gemiddeld elders: {np.mean(andere):.4f}")


if __name__ == "__main__":
    main()
