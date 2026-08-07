---
description: Draai de volledige validatie — demo, tests, doorvoer, baselines
allowed-tools: PowerShell, Read, Edit
---

Volledige validatie van de simulator. Draai in deze volgorde en stop bij de
eerste die faalt:

```powershell
python scripts/demo.py         # verwacht: chest={2: 35} na 1200 ticks
python -m pytest -q            # 39 tests, moeten allemaal groen zijn
python -m factosim.bench       # doorvoer + vloer-baseline
python scripts/baselines.py    # random baseline per curriculum-task
```

(`python -m pytest`, niet `pytest` — de exe staat op deze machine niet op PATH.)

Vergelijk de uitkomsten met de referentiewaarden in `docs/FINDINGS.md`:

| Check | Verwacht |
|---|---|
| demo | 23 platen |
| pytest | 93 passed |
| doorvoer | 0,2–0,3 M env-ticks/s op ARM64, vlak over n_envs |
| B.001 | ~0,39 % |
| B.002 | ~0,42 % |

Rapporteer per regel: gelijk / afwijkend. Bij afwijking: dat is een
regressie in `sim.py` of `env.py`, niet ruis — zoek uit welke wijziging het
veroorzaakt vóór je verder gaat. Baselines zijn seed-afhankelijk maar met
seed 0 en 512×12 episodes reproduceren ze exact.

Let op: die twee baselinecijfers zijn `baselines.py` met zijn eigen
default (6144 potjes). Ze zijn **niet** hetzelfde als de vloer in F12, die
met 40 960 potjes gemeten is — zie F12 §"De vloer is minder precies dan we
hem opschreven". Voor regressiedetectie is exacte reproductie met seed 0
wat telt, niet het absolute getal.

De benchmark duurt op deze machine enkele minuten. Draai hem in de
achtergrond en ga ondertussen niet aan `sim.py` zitten.
