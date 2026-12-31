"""H.001 per windrichting en offset: welke van de twaalf patronen kent hij?

**Het totaal verbergt waar het misgaat.** Op G.002 haalde een seed 77,6 %
terwijl één windrichting op exact 0,0 % stond, en wélke richting dat was
verschilde per seed (F49). Een gemiddelde over te weinig patronen leest als
een structureel tekort terwijl het een verloren muntworp is.

H.001 heeft vier windrichtingen maal drie offsets = twaalf patronen, en de
uitkomst per patroon is in de praktijk binair: 0 % of 100 %. De score kan dus
maar dertien waarden aannemen. Wie die als continu leest, trekt conclusies uit
ruis -- dezelfde val als bij B.002 (`b002_per_gat.py`).

De uitsplitsing beantwoordt drie vragen in één tabel:

    kolom offset 0     houdt hij de rechte stukken vast, of betaalt hij ze in
                       om bochten te leren?
    kolom offset +-1   leert hij afbuigen, en naar beide kanten even goed?
    rij per richting   valt er een windrichting volledig weg, zoals op G.002?

De env-instellingen komen uit `config.json` van de run, niet uit defaults in
dit bestand: evalueren met andere maskers dan waarmee getraind is, meet iets
anders dan de training deed.

    python scripts/h001_per_richting.py --run experiments/runs/<runmap>
    python scripts/h001_per_richting.py --run <runmap> --seed 1 --episodes 20
    python scripts/h001_per_richting.py --scripted     # controle: alles oplosbaar?
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import torch

from factosim.agents import ScriptedAgent
from factosim.sim import Config
from factosim.tasks import ORE_PATCH, make
from factosim.train.ppo import ActorCritic, apply_mask

NAAM = {0: "noord", 1: "oost", 2: "zuid", 3: "west"}

# Wat een G/H-run standaard aan heeft. Alleen gebruikt als er geen run is
# meegegeven -- met een run winnen de gemeten waarden uit config.json.
STANDAARD = {"klaar_bonus": 3.0, "dyn_masker": True,
             "frontier": True, "instroom": True}


def bouw(task, n_envs, seed, grid=12, **env_params):
    # Het ertsveld moet op het bord passen; bij een klein grid schuift het mee.
    y, x, h, w = ORE_PATCH
    patch = (min(y, grid - h), min(x, grid - w), h, w)
    kw = {k: v for k, v in env_params.items()
          if k in ("klaar_bonus", "transport_bonus", "dode_belt_straf",
                   "nabij_bonus", "dyn_masker", "frontier", "instroom")}
    # Het BUDGET hoort er ook bij. Een policy die op vijf beurten getraind is,
    # geëvalueerd met acht, krijgt drie ongetrainde beurten cadeau -- dan meet
    # je iets anders dan er getraind is. `budget_override` staat in
    # `config.json`; `build_steps` daar was tot 2026-08-11 de default van de
    # task en niet wat de run werkelijk gebruikte.
    budget = env_params.get("budget_override") or env_params.get("build_steps")
    if budget:
        kw["budget"] = int(budget)
    return make(task, Config(n_envs=n_envs, height=grid, width=grid,
                             ore_patch=patch, seed=seed,
                             fast_replace=env_params.get("fast_replace", False)),
                **kw)


def lees_run(runmap, seed):
    """Env-instellingen en checkpoint uit een runmap halen."""
    runmap = Path(runmap)
    cfg = json.loads((runmap / "config.json").read_text(encoding="utf-8"))
    p = runmap / f"seed{seed}"
    ckpt_pad = p / "checkpoint.pt"
    if not ckpt_pad.exists():
        # De administratie wijst naar de gewichten als die elders staan.
        wijzer = p / "checkpoint.txt"
        if not wijzer.exists():
            raise SystemExit(f"geen checkpoint voor seed {seed} in {runmap}")
        ckpt_pad = Path(wijzer.read_text(encoding="utf-8").strip())
    if not ckpt_pad.exists():
        raise SystemExit(f"checkpoint bestaat niet: {ckpt_pad}")
    return cfg, torch.load(ckpt_pad, map_location="cpu", weights_only=False)


def meet(env, kiezer, episodes):
    """(richting, offset) -> (gelukt, totaal), over `episodes` resets."""
    raak = {}
    for _ in range(episodes):
        obs = env.reset()
        d = np.asarray(env.richting).copy()
        off = np.asarray(env.offset).copy()
        info = None
        for _ in range(env.build_steps):
            obs, _, _, info = env.step(kiezer(env, obs))
        ok = info["produced"] > 0
        for r in np.unique(d):
            for o in np.unique(off):
                sel = (d == r) & (off == o)
                if not sel.any():
                    continue
                g, t = raak.get((int(r), int(o)), (0, 0))
                raak[(int(r), int(o))] = (g + int(ok[sel].sum()),
                                          t + int(sel.sum()))
    return raak


def toon(raak, titel):
    offsets = sorted({o for _, o in raak})
    print(f"\n{titel}\n")
    print("| richting | " + " | ".join(f"offset {o:+d}" for o in offsets)
          + " | totaal |")
    print("|" + "---|" * (len(offsets) + 2))

    kol = {o: [0, 0] for o in offsets}
    for r in range(4):
        cellen, rij = [], [0, 0]
        for o in offsets:
            g, t = raak.get((r, o), (0, 0))
            cellen.append(f"{100 * g / t:5.1f} %" if t else "    --")
            rij[0] += g; rij[1] += t
            kol[o][0] += g; kol[o][1] += t
        if rij[1]:
            print(f"| {NAAM[r]:<8} | " + " | ".join(cellen)
                  + f" | {100 * rij[0] / rij[1]:5.1f} % |")

    cellen = [f"{100 * kol[o][0] / kol[o][1]:5.1f} %" if kol[o][1] else "    --"
              for o in offsets]
    tg = sum(v[0] for v in kol.values())
    tt = sum(v[1] for v in kol.values())
    print("| **totaal** | " + " | ".join(cellen)
          + f" | **{100 * tg / tt:5.1f} %** |")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", default=None, metavar="MAP",
                   help="runmap met config.json en seed<n>/checkpoint")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--episodes", type=int, default=20,
                   help="elk 512 werelden; 20 geeft ~850 per patroon")
    p.add_argument("--task", default="H.001")
    p.add_argument("--scripted", action="store_true",
                   help="meet ScriptedAgent -- staat er ergens geen 100 %%, "
                        "dan is de task stuk en niet de agent")
    args = p.parse_args()

    if args.scripted or not args.run:
        env = bouw(args.task, 512, args.seed + 10_000, **STANDAARD)
        agent = ScriptedAgent(env)
        raak = meet(env, lambda e, obs: agent.act(obs), args.episodes)
        toon(raak, f"{args.task}  --  ScriptedAgent  "
                   f"({args.episodes} episodes x 512 werelden)")
        return

    cfg, ckpt = lees_run(args.run, args.seed)
    taak = ckpt.get("task", args.task)
    env_params = cfg.get("env_params", STANDAARD)
    env = bouw(taak, cfg.get("n_envs", 512), args.seed + 10_000,
               cfg.get("grid", 12), **env_params)

    ppo = ckpt.get("ppo_config", {})
    net = ActorCritic(env.n_channels, env.n_actions,
                      env.cfg.height, env.cfg.width,
                      tuple(ppo.get("channels", (32, 64))),
                      conv_head=ppo.get("conv_head", False),
                      head_dilations=tuple(ppo.get("head_dilations", ())))
    net.load_state_dict(ckpt["model"])
    net.eval()

    dyn = getattr(env, "dyn_masker", False)
    vast = None if dyn else torch.as_tensor(env.action_mask())

    def kies(e, obs):
        # Greedy: we meten wat hij KAN, niet hoe vaak hij het toevallig gokt.
        mask = (torch.as_tensor(np.ascontiguousarray(e.geldige_acties()))
                if dyn else vast)
        with torch.no_grad():
            logits, _ = net(torch.from_numpy(obs))
        return apply_mask(logits, mask).argmax(-1).numpy()

    raak = meet(env, kies, args.episodes)
    toon(raak, f"{taak}  --  {Path(args.run).name}  seed {args.seed}  "
               f"({args.episodes} episodes x 512 werelden, greedy)")


if __name__ == "__main__":
    main()
