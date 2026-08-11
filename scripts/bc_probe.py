"""BC-probe: KAN het netwerk de scripted policy uitdrukken, of vindt PPO hem niet?

Supervised trainen op trajecten van `ScriptedAgent` haalt exploratie volledig
uit de vergelijking — het antwoord staat in de data. Dat scheidt de twee
verklaringen die anders allebei "de agent leert het niet" opleveren:

    100 % accuracy  ->  REPRESENTATIE is in orde, het is een EXPLORATIE-probleem
    lager           ->  het netwerk kan de functie niet, meer PPO-budget is
                        weggegooid

Draait per architectuur, zodat meteen zichtbaar is of het receptieve veld de
bottleneck is. Met `head_dilations=[]` kijkt een actie-logit 3 tegels ver
(`bereik()`); met `(2, 4)` negen. Op H.001 is 27 % van de scripted zetten
verder van de kist dan drie tegels — die zetten zijn dan blind.

    python scripts/bc_probe.py --task H.001
    python scripts/bc_probe.py --task G.003 --epochs 40

Zelfde aanpak als de gedragskloning in F44, nu per bereik uitgesplitst.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import torch
import torch.nn as nn

from factosim.agents import ScriptedAgent
from factosim.sim import Config
from factosim.tasks import ORE_PATCH, TASKS
from factosim.train.ppo import ActorCritic, apply_mask, bereik

RICHTING = {0: "noord", 1: "oost", 2: "zuid", 3: "west"}
VLAGGEN = dict(dyn_masker=True, frontier=True, instroom=True, klaar_bonus=3.0)


def verzamel(taak, n_envs, rondes, seed, device):
    """(observatie, actie, masker) van de scripted agent, plus het patroon.

    Het masker gaat mee omdat de policy er ook mee traint: zonder zou de
    cross-entropy over acties gaan die nooit gekozen kunnen worden.
    """
    env = TASKS[taak](Config(n_envs=n_envs, height=12, width=12,
                             ore_patch=ORE_PATCH, seed=seed), **VLAGGEN)
    O, A, M, P = [], [], [], []
    for _ in range(rondes):
        obs = env.reset()
        agent = ScriptedAgent(env)
        d = env.richting.copy() if hasattr(env, "richting") else np.zeros(n_envs, int)
        off = env.offset.copy() if hasattr(env, "offset") else np.zeros(n_envs, int)
        for _ in range(env.build_steps):
            a = np.asarray(agent.act(obs))
            O.append(obs.copy()); A.append(a.copy())
            M.append(env.geldige_acties().copy())
            P.append(np.stack([d, off], 1))
            obs, _, _, _ = env.step(a)
    return (torch.from_numpy(np.concatenate(O)).to(device),
            torch.from_numpy(np.concatenate(A)).long().to(device),
            torch.from_numpy(np.concatenate(M)).to(device),
            np.concatenate(P), env)


def blinde_zetten(taak, n_envs, seed, dilations):
    """Welk deel van de scripted zetten ligt buiten het bereik van de actor?

    Chebyshev-afstand tussen de cel waar gebouwd wordt en de doelkist. Ligt die
    verder dan `bereik()`, dan is het doel voor die logit onzichtbaar en moet
    de zet uit iets anders volgen dan uit "waar moet ik heen".
    """
    env = TASKS[taak](Config(n_envs=n_envs, height=12, width=12,
                             ore_patch=ORE_PATCH, seed=seed), **VLAGGEN)
    obs = env.reset()
    agent = ScriptedAgent(env)
    r = bereik(tuple(dilations))
    blind, totaal = 0, 0
    for _ in range(env.build_steps):
        a = np.asarray(agent.act(obs))
        place, y, x, _, _ = env.decode(a)
        d = np.maximum(np.abs(y - env.rij_kist), np.abs(x - env.kol_kist))
        blind += int((place & (d > r)).sum())
        totaal += int(place.sum())
        obs, _, _, _ = env.step(a)
    return blind / max(totaal, 1), r


def train_bc(X, Y, M, net, epochs, device, batch=1024, lr=1e-3):
    par = [p for n, p in net.named_parameters() if not n.startswith("critic")]
    opt = torch.optim.Adam(par, lr=lr)
    n = len(X)
    for _ in range(epochs):
        perm = torch.randperm(n, device=device)
        for i in range(0, n, batch):
            idx = perm[i:i + batch]
            logits, _ = net(X[idx])
            verlies = nn.functional.cross_entropy(
                apply_mask(logits, M[idx]), Y[idx])
            opt.zero_grad(set_to_none=True)
            verlies.backward()
            opt.step()
    with torch.no_grad():
        goed = []
        for i in range(0, n, 4096):
            lg, _ = net(X[i:i + 4096])
            goed.append((apply_mask(lg, M[i:i + 4096]).argmax(-1)
                         == Y[i:i + 4096]).cpu().numpy())
    return np.concatenate(goed)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--task", default="H.001")
    p.add_argument("--n-envs", type=int, default=256)
    p.add_argument("--rondes", type=int, default=8)
    p.add_argument("--epochs", type=int, default=30)
    p.add_argument("--seed", type=int, default=11)
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    a = p.parse_args()

    print(f"BC-probe op {a.task} — kán het netwerk de scripted policy uitdrukken?\n")
    X, Y, M, P, env = verzamel(a.task, a.n_envs, a.rondes, a.seed, a.device)
    print(f"data: {len(X):,} (observatie, actie)-paren\n")

    print(f"{'bereik':>7s} {'dilations':>11s} {'params actor':>13s} "
          f"{'blinde zetten':>14s} {'accuracy':>10s}")
    print("-" * 60)
    resultaten = {}
    for dil in ((), (2, 4)):
        blind, r = blinde_zetten(a.task, 512, a.seed + 1, dil)
        torch.manual_seed(0)
        net = ActorCritic(env.n_channels, env.n_actions, 12, 12,
                          conv_head=True, head_dilations=dil).to(a.device)
        goed = train_bc(X, Y, M, net, a.epochs, a.device)
        resultaten[dil] = goed
        n_par = sum(x.numel() for x in net.actor_ruimte.parameters())
        print(f"{r:>7d} {str(list(dil)):>11s} {n_par:>13,d} "
              f"{blind:>13.0%} {goed.mean():>10.2%}")

    # per patroon, want een gemiddelde verbergt een dood patroon
    if a.task.startswith("H"):
        print(f"\nAccuracy per patroon (bereik 3 / bereik 9):")
        print(f"{'':>8s}" + "".join(f"{f'off {o:+d}':>16s}" for o in (-1, 0, 1)))
        for r in range(4):
            rij = ""
            for o in (-1, 0, 1):
                k = (P[:, 0] == r) & (P[:, 1] == o)
                rij += (f"{resultaten[()][k].mean():>7.1%}"
                        f"{resultaten[(2, 4)][k].mean():>9.1%}")
            print(f"{RICHTING[r]:>8s}{rij}")

    print("\n100 % in beide  -> de representatie is in orde, het is EXPLORATIE")
    print("alleen met dilations -> het receptieve veld is de bottleneck")


if __name__ == "__main__":
    main()
