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
python scripts/baselines.py    # random baseline per curriculum-taak
```

(`python -m pytest`, niet `pytest` — de exe staat op deze machine niet op PATH.)

Vergelijk de uitkomsten met de referentiewaarden in `docs/FINDINGS.md`:

| Check | Verwacht |
|---|---|
| demo | 35 platen |
| pytest | 39 passed |
| doorvoer | 0,2–0,3 M env-ticks/s op ARM64, vlak over n_envs |
| t1_gap | ~0,31 % |
| t2_belt | ~0,016 % |
| t3_smelt / t4_scratch | 0 % |

Rapporteer per regel: gelijk / afwijkend. Bij afwijking: dat is een
regressie in `sim.py` of `env.py`, niet ruis — zoek uit welke wijziging het
veroorzaakt vóór je verder gaat. Baselines zijn seed-afhankelijk maar met
seed 0 en 512×12 episodes reproduceren ze exact.

De benchmark duurt op deze machine enkele minuten. Draai hem in de
achtergrond en ga ondertussen niet aan `sim.py` zitten.
