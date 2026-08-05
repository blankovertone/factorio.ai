"""Stap 1 uit het plan: kan IK het scenario zelf oplossen door te bouwen?
Zo niet, dan is de environment kapot -- dat wil je weten voor je traint.

Draai:  python scripts/demo.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factosim.sim import Config, FactoSim, DRILL, BELT, INSERTER, FURNACE, CHEST
from factosim.render import render, legend

cfg = Config(n_envs=2, height=10, width=12, ore_patch=(4, 1, 2, 2))
sim = FactoSim(cfg)


def P(y, x, ent, d=1):
    sim.place([0], [y], [x], [ent], [d])


# drill op erts, kijkt naar oost, duwt op belt
P(4, 2, DRILL, 1)
for x in range(3, 8):
    P(4, x, BELT, 1)
P(4, 8, INSERTER, 1)      # belt -> furnace
P(4, 9, FURNACE, 1)
P(4, 10, INSERTER, 1)     # furnace -> chest
P(4, 11, CHEST, 1)

print(legend())
print()
print(render(sim))
print()
sim.step(1200)
print(render(sim))
