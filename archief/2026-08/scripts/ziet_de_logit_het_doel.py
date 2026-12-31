"""Ziet de actie-logit van een cel het doel, of alleen de critic?

Draai:
    python scripts/ziet_de_logit_het_doel.py experiments/runs/<map> --seed 1
    python scripts/ziet_de_logit_het_doel.py <map> --seed 1 --task I.001

De vraag waar dit uit ontstond (2026-08-11): de kist STAAT in de observatie,
dus het netwerk "weet" waar hij is. Waarom helpt een richtingkanaal dan nog?

Antwoord: weten en kunnen gebruiken zijn twee plekken in hetzelfde netwerk.
De critic is een Linear over de hele geflatte body en ziet het bord; de
conv-kop berekent de logits van cel (y,x) uit een venster van
`receptief_veld()` rond die cel en uit niets anders. Dit script meet dat
verschil door de kist in de observatie te VERPLAATSEN en te kijken wat er
beweegt -- geen formule maar een interventie.

Verwacht bij een kop zonder dilations (bereik 3): buiten dat bereik is
`max |dlogit|` exact nul, terwijl `|dvalue|` gewoon meebeweegt. Zie F56.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from factosim.sim import Config, CHEST                              # noqa: E402
from factosim.tasks import make, ORE_PATCH                           # noqa: E402
from factosim.train.migrate import migreer_naar_nu                   # noqa: E402
from factosim.train.ppo import ActorCritic, receptief_veld, bereik   # noqa: E402


def lees_run(runmap, seed):
    """Checkpointpad en de netwerkvorm uit de administratie halen."""
    runmap = Path(runmap)
    cfg = json.loads((runmap / "config.json").read_text(encoding="utf-8"))
    p = runmap / f"seed{seed}"
    pad = p / "checkpoint.pt"
    if not pad.exists():
        # De administratie wijst naar de gewichten als die elders staan
        # (DEC-10: checkpoints buiten OneDrive).
        pad = Path((p / "checkpoint.txt").read_text(encoding="utf-8").strip())
    rc = next(r for r in cfg["runs"] if r["seed"] == seed)["config"]
    return pad, cfg, rc


def bouw_net(env, pad, rc):
    ck = torch.load(pad, map_location="cpu", weights_only=False)
    model, _ = migreer_naar_nu(ck["model"])
    net = ActorCritic(env.n_channels, env.n_actions, env.cfg.height,
                      env.cfg.width, tuple(rc["channels"]),
                      conv_head=rc["conv_head"],
                      head_dilations=rc.get("head_dilations") or [])
    net.load_state_dict(model)
    net.eval()
    return net


def logits_van(net, obs):
    with torch.no_grad():
        lg, v = net(torch.as_tensor(obs, dtype=torch.float32))
    return lg.numpy(), v.numpy()


def verplaats_kist(env, obs, van, naar, met_pijlen):
    """De kist weghalen op `van` en neerzetten op `naar`, in de OBSERVATIE.

    Alles wat de kist markeert gaat mee: het entiteitskanaal en het
    doelkanaal, en -- als de task ze vult -- de twee richtingkanalen. Dat
    laatste is precies het verschil dat dit script zichtbaar maakt.
    """
    o = obs.copy()
    for k in (CHEST, env.k_doel):
        o[:, k, van[0], van[1]] = 0.0
        o[:, k, naar[0], naar[1]] = 1.0
    if met_pijlen:
        h, w = env.cfg.height, env.cfg.width
        o[:, env.k_doel_dy] = (naar[0] - np.arange(h))[:, None] / h
        o[:, env.k_doel_dx] = (naar[1] - np.arange(w))[None, :] / w
    return o


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run_dir")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--task", default=None,
                   help="default: de task uit config.json")
    p.add_argument("--wereld-seed", type=int, default=3)
    a = p.parse_args()

    pad, cfg, rc = lees_run(a.run_dir, a.seed)
    task = a.task or cfg["task"]
    grid = cfg.get("grid", 12)
    env = make(task, Config(n_envs=1, height=grid, width=grid,
                            ore_patch=ORE_PATCH, seed=a.wereld_seed))
    obs = env.reset()
    net = bouw_net(env, pad, rc)

    dil = rc.get("head_dilations") or []
    b = bereik(dil)
    kist = (int(env.rij_kist[0]), int(env.kol_kist[0]))
    uit = (int(env.doel_y[0, 1]), int(env.doel_x[0, 1]))
    print(f"{task}, checkpoint {pad}")
    print(f"kop: conv_head={rc['conv_head']}, dilations={dil or '-'}, "
          f"receptief veld {receptief_veld(dil)}, bereik {b} tegels")
    print(f"pijlen (doelrichting): {env.doelrichting}")
    print(f"kist op {kist}, uitvoertegel op {uit}\n")

    lg0, v0 = logits_van(net, obs)
    cel = uit[0] * grid + uit[1]
    idx = list(range(2 + cel * 12, 2 + (cel + 1) * 12))
    bezet = env.sim.ent[0] != 0

    print(f"{'kist naar':>12s} {'afst.':>6s} "
          f"{'max |dlogit| op uitvoertegel':>30s} {'|dvalue|':>10s}")
    print("-" * 64)
    for y in range(0, grid, 2):
        for x in range(0, grid, 3):
            naar = (y, x)
            if bezet[naar] or naar == kist or naar == uit:
                continue
            o = verplaats_kist(env, obs, kist, naar, env.doelrichting)
            lg, v = logits_van(net, o)
            afst = max(abs(naar[0] - uit[0]), abs(naar[1] - uit[1]))
            print(f"{str(naar):>12s} {afst:>6d} "
                  f"{np.abs(lg[0, idx] - lg0[0, idx]).max():>30.3e} "
                  f"{abs(float(v[0] - v0[0])):>10.3e}")

    print(f"\nEen nul in de derde kolom bij afstand > {b} is geen afronding: "
          f"de kop\nkan die cel niet zien. De vierde kolom laat zien dat het "
          f"NETWERK het wel weet\n-- de critic leest het hele bord (F56).")


if __name__ == "__main__":
    main()
