"""Stap 1 uit het plan: kan IK het scenario zelf oplossen door te bouwen?
Zo niet, dan is de environment kapot -- dat wil je weten voor je traint.

De keten komt uit `tasks.plaatketen()` en staat hier niet nog een keer. Toen
de drill 3x3 werd, bleek een tweede kopie van een layout precies het soort
ding dat stil achterblijft.

Draai:  python scripts/demo.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factosim.explain import LEGENDA, render_grid
from factosim.sim import Config, FactoSim, PLATE
from factosim.tasks import ORE_PATCH, plaatketen, zet_coal_bron

sim = FactoSim(Config(n_envs=2, height=12, width=12, ore_patch=ORE_PATCH))

for (y, x, ent, d) in plaatketen():
    if not sim.place([0], [y], [x], [ent], [d])[0]:
        raise SystemExit(f"plaatsing mislukt: type {ent} op ({y},{x})")
# De furnace is een burner: zonder coal in de bron-kist staat hij stil.
zet_coal_bron(sim)

print(LEGENDA)
print(render_grid(sim, 0, kop="GEBOUWD -- drill -> belt -> inserter -> furnace "
                             "-> inserter -> kist, gestookt op coal"))
print()
sim.step(1200)
print(render_grid(sim, 0, kop="NA 1200 TICKS"))
print(f"\n-> {int(sim.chest[0, PLATE])} platen (referentie F1)")
