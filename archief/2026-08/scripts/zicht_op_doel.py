"""Hoeveel scripted zetten liggen buiten het bereik van een actie-logit?

De conv-head kijkt met `head_dilations=[]` drie tegels ver (`bereik()`). Ligt
de doelkist verder, dan is die logit BLIND: hij kan niet weten waar het heen
moet en de zet moet uit iets anders volgen.

Dit meet het RECEPTIEVE VELD en verandert dus niet door de richtingkanalen te
introduceren -- het blijft de referentie voor hoeveel zetten zonder die
kanalen blind zouden zijn.

    python scripts/zicht_op_doel.py
    python scripts/zicht_op_doel.py --dilations 2 4
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from factosim.agents import ScriptedAgent
from factosim.sim import Config
from factosim.tasks import ORE_PATCH, TASKS
from factosim.train.ppo import bereik, receptief_veld

VLAGGEN = dict(dyn_masker=True, frontier=True, instroom=True)


def meet(taak, r, n_envs=512, seed=5):
    """Aandeel plaatsingen waarvan de kist verder dan `r` tegels weg ligt."""
    env = TASKS[taak](Config(n_envs=n_envs, height=12, width=12,
                             ore_patch=ORE_PATCH, seed=seed), **VLAGGEN)
    obs, agent = env.reset(), ScriptedAgent(env)
    blind = totaal = 0
    per_beurt = []
    for _ in range(env.build_steps):
        a = np.asarray(agent.act(obs))
        place, y, x, _, _ = env.decode(a)
        # Chebyshev: het receptieve veld is een vierkant, geen cirkel
        d = np.maximum(np.abs(y - env.rij_kist), np.abs(x - env.kol_kist))
        b, t = int((place & (d > r)).sum()), int(place.sum())
        blind += b
        totaal += t
        per_beurt.append(b / t if t else float("nan"))
        obs, _, _, _ = env.step(a)
    return blind / max(totaal, 1), per_beurt


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--dilations", type=int, nargs="*", default=[])
    p.add_argument("--taken", nargs="*",
                   default=["G.001", "G.002", "G.003", "H.001"])
    a = p.parse_args()

    r = bereik(tuple(a.dilations))
    print(f"head_dilations={a.dilations or '[]'} -> receptief veld "
          f"{receptief_veld(tuple(a.dilations))}, bereik {r} tegels\n")
    print(f"{'task':>7s} {'ketenlengte':>12s} {'blinde zetten':>14s}")
    print("-" * 38)
    lengtes = {"G.001": 3, "G.002": 4, "G.003": 6, "H.001": "3-4"}
    for t in a.taken:
        frac, per = meet(t, r)
        print(f"{t:>7s} {str(lengtes.get(t, '?')):>12s} {frac:>13.0%}")
    print("\nBlind = de doelkist ligt verder dan het bereik van die actie-logit.")
    print("De ladder gaat naar ketenlengte 6, 8, 10 — dit groeit dus mee.")


if __name__ == "__main__":
    main()
