"""C.002 per rij-afstand tussen drill en kist: waar zit de resterende fout?

De keten loopt van de drill-uitvoer naar de inserter. Ligt de kist op dezelfde
rij, dan is het een rechte lijn; ligt hij hoger of lager, dan moet de agent
een bocht maken. **Die bocht is waar het misgaat** -- op 1M zakte de score van
89 % bij dezelfde rij naar 13 % bij vier rijen verschil (F41, F42).

`frac_nonzero` is hier een telling: een wereld produceert of niet. De
klaar-bonus telt dus niet mee in wat dit script rapporteert, en de env wordt
bewust zónder die bonus gebouwd -- hij verandert het gedrag niet (de policy
kiest op de observatie), maar zo staat er nergens een gewogen getal waar een
telling hoort.

    python scripts/c002_per_afstand.py --run experiments/runs/<runmap>
    python scripts/c002_per_afstand.py --run <map> --vergelijk <andere map>
    python scripts/c002_per_afstand.py          # alleen vloer en plafond
"""
import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from factosim.agents import RandomAgent, ScriptedAgent
from factosim.sim import Config
from factosim.tasks import ORE_PATCH, TASKS

VLAGGEN = ("dyn_masker", "frontier", "instroom")


def bouw(runmap, n_envs, seed):
    """De env zoals de run hem had -- vlaggen uit zijn eigen config.json.

    Zonder dit speelt de policy in een andere wereld dan waarin hij getraind
    is, en dat toont gedrag dat hij nooit gehad heeft (F38).
    """
    p, fr = {}, False
    if runmap is not None:
        c = json.load(open(Path(runmap) / "config.json", encoding="utf-8"))
        e = c["env_params"]
        p = {k: e.get(k, False) for k in VLAGGEN}
        fr = e.get("fast_replace", False)
    return TASKS["C.002"](Config(n_envs=n_envs, height=12, width=12,
                                 ore_patch=ORE_PATCH, seed=seed,
                                 fast_replace=fr), **p)


def laad_net(runmap, env, seed=0):
    import torch
    from factosim.train.migrate import migreer_naar_nu
    from factosim.train.ppo import ActorCritic

    wijzer = Path(runmap) / f"seed{seed}" / "checkpoint.txt"
    pad = Path(wijzer.read_text(encoding="utf-8").strip()) if wijzer.exists() \
        else Path(runmap) / f"seed{seed}" / "checkpoint.pt"
    ck = torch.load(pad, map_location="cpu", weights_only=False)
    cfg = ck.get("ppo_config", {})
    model, _ = migreer_naar_nu(ck["model"])
    net = ActorCritic(env.n_channels, env.n_actions, env.cfg.height,
                      env.cfg.width, tuple(cfg.get("channels", (32, 64))),
                      conv_head=bool(cfg.get("conv_head", False)),
                      head_dilations=tuple(cfg.get("head_dilations", ())))
    net.load_state_dict(model)
    net.eval()
    return net


def speel(env, agent_of_net, n_envs):
    """Eén episode over alle werelden; geeft (scoorde, afstand, klaar, zetten)."""
    import torch
    from factosim.train.ppo import apply_mask

    obs = env.reset()
    afstand = np.abs(env.rij_kist - env.rij_drill)
    is_net = hasattr(agent_of_net, "forward")
    for _ in range(env.build_steps):
        if is_net:
            m = torch.as_tensor(np.ascontiguousarray(env.geldige_acties())) \
                if env.dyn_masker else torch.as_tensor(env.action_mask())
            with torch.no_grad():
                lg, _ = agent_of_net(torch.from_numpy(obs))
            a = apply_mask(lg, m).argmax(-1).numpy()
        else:
            a = np.asarray(agent_of_net.act(obs))
        obs, _, _, info = env.step(a)
    return (info["produced"] > 0, afstand, info["klaar_beurt"] > 0,
            env._eigen.sum(axis=(1, 2)))


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--run", default=None, help="runmap met seed0/checkpoint.txt")
    p.add_argument("--vergelijk", default=None, help="tweede runmap ernaast")
    p.add_argument("--n-envs", type=int, default=1024)
    p.add_argument("--seed", type=int, default=4242)
    a = p.parse_args()

    kolommen, namen = [], []
    for runmap, label in ((None, "random"), (None, "scripted"),
                          (a.run, "policy"), (a.vergelijk, "vergelijk")):
        if label in ("policy", "vergelijk") and runmap is None:
            continue
        env = bouw(a.run or runmap, a.n_envs, a.seed)
        if label == "random":
            speler = RandomAgent(env, seed=0)
        elif label == "scripted":
            speler = ScriptedAgent(env)
        else:
            env = bouw(runmap, a.n_envs, a.seed)
            speler = laad_net(runmap, env)
        kolommen.append(speel(env, speler, a.n_envs))
        namen.append(Path(runmap).name[11:] if label == "vergelijk"
                     else label)

    afstand = kolommen[0][1]
    print(f"C.002 per rij-afstand tussen drill en kist "
          f"({a.n_envs} werelden, seed {a.seed})\n")
    print(f"{'rijen':>6s} {'aandeel':>8s} " +
          "".join(f"{n[:13]:>14s}" for n in namen))
    print("-" * (16 + 14 * len(namen)))
    for d in range(int(afstand.max()) + 1):
        k = afstand == d
        if k.sum() < 5:
            continue
        print(f"{d:>6d} {k.mean():>7.1%} " +
              "".join(f"{sc[k].mean():>13.1%} " for sc, *_ in kolommen))
    print("-" * (16 + 14 * len(namen)))
    print(f"{'totaal':>6s} {'':>8s} " +
          "".join(f"{sc.mean():>13.1%} " for sc, *_ in kolommen))

    print(f"\n{'':>15s} " + "".join(f"{n[:13]:>14s}" for n in namen))
    print(f"{'klaar gezegd':>15s} " +
          "".join(f"{kl.mean():>13.1%} " for _, _, kl, _ in kolommen))
    print(f"{'belts gelegd':>15s} " +
          "".join(f"{z.mean():>13.1f} " for *_, z in kolommen))

    # Waar zit het gewicht: rechte lijnen of bochten?
    for (sc, _, _, _), naam in zip(kolommen, namen):
        recht, bocht = afstand == 0, afstand >= 2
        print(f"\n{naam}: rechte lijn {sc[recht].mean():.1%}, "
              f"bocht (2+ rijen) {sc[bocht].mean():.1%}, "
              f"kloof {sc[recht].mean() - sc[bocht].mean():+.1%}")


if __name__ == "__main__":
    main()
