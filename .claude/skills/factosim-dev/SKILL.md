---
name: factosim-dev
description: Werken aan de factosim-simulator of environment — entiteiten toevoegen, sim-gedrag wijzigen, bugs in belts/inserters/machines opsporen, of observatie/actie/reward aanpassen. Gebruik dit vóór je iets in factosim/sim.py of factosim/env.py verandert.
---

# Werken aan factosim

De simulator is de fundering van het hele project. Een stille regressie
hier maakt elk trainingsresultaat waardeloos en je merkt het pas als een
run "gewoon niet leert". Daarom deze volgorde.

## Voordat je iets wijzigt

1. **Lees [`docs/ARCHITECTURE.md`](../../../docs/ARCHITECTURE.md).** Vooral
   §3 (tick-volgorde) en §6 (bewuste versimpelingen). Veel "bugs" zijn
   gedocumenteerde keuzes.
2. **Draai de sanity check:** `python scripts/demo.py` → 35 platen. Klopt
   dat nu al niet, dan is er iets anders stuk.
3. **Draai `python -m pytest`.** Groen vóór je begint (39 tests), zodat je
   weet dat wat je straks breekt, van jou is.

## De gouden regels

### 1. Vectorisatie
Een Python-loop over de N-dimensie is een bug. Alles werkt op `(N, H, W)`.
Loops over de grid-diagonaal binnen een fixed-point mogen wel.

### 2. Reproduceer eerst, fix daarna
Een sim-bug reproduceer je in een test met een minimale layout — twee
belts, of één inserter — niet in een trainingsrun. Kun je hem niet in een
test vangen, dan begrijp je hem nog niet.

```python
cfg = Config(n_envs=1, height=5, width=5, ore_patch=(0, 0, 1, 1))
sim = FactoSim(cfg)
sim.place([0], [2], [1], [BELT], [1])
sim.place([0], [2], [2], [BELT], [1])
sim.item[0, 2, 1] = ORE
sim.step(cfg.belt_period)
assert sim.item[0, 2, 2] == ORE and sim.item[0, 2, 1] == NO_ITEM
```

### 3. Volgorde in de tick is gedrag, geen detail
`machines → inserters → belts` bepaalt of een item in dezelfde tick door
twee stappen heen kan. Verander je die volgorde, dan verandert de doorvoer
van elke bestaande layout en zijn alle eerdere metingen ongeldig. Doe het
niet zonder DEC-entry.

### 4. Conflicten deterministisch oplossen
Twee belts naar dezelfde cel: laagste bron-index wint (`np.minimum.at`).
Geen random tiebreak — reproduceerbaar boven realistisch.

### 5. Na `place()` altijd `_refresh_targets()`
`front`/`back` zijn afgeleid van `dirn`. Vergeet je de refresh, dan duwen
nieuwe entiteiten naar de verkeerde cel — stil, zonder foutmelding.

## Een nieuwe entiteit toevoegen

Dit raakt meer plekken dan je denkt. Loop ze allemaal langs:

1. `sim.py` — constante bij de `range()`-enum, `N_ENT` ophogen,
   `PLACEABLE` aanvullen, `ENT_CHAR` erbij
2. `sim.py` — plaatsingsregels in `place()` (mag hij overal?)
3. `sim.py` — gedrag in `_step_machines()` of een eigen stap
4. `sim.py` — kan een inserter hem als bron/doel gebruiken? Dan
   `_step_inserters()` aanpassen
5. `env.py` — `n_channels` klopt automatisch via `N_ENT`, maar check of
   het nieuwe type directioneel is (`directional = np.isin(...)`)
6. `env.py` — de actieruimte groeit; **bestaande checkpoints breken**
7. `render.py` — een teken erbij, anders crasht de render
8. `tests/` — minstens één test voor het nieuwe gedrag
9. `docs/ARCHITECTURE.md` — §2 en eventueel §6

Punt 6 is de reden om dit niet lichtvaardig te doen: elke wijziging aan de
actieruimte maakt eerdere policies onbruikbaar.

## De reward of observatie wijzigen

Dat is **geen refactor maar een experiment**. Gebruik
`.claude/commands/experiment.md`: hypothese, baseline, één variabele, drie
seeds. Reward-shaping voelt als een implementatiedetail en is het niet —
het is de belangrijkste hyperparameter die je hebt.

## Debug-gereedschap

```python
from factosim import render, legend
print(legend())
print(render(sim, env=0))     # ASCII, per env
```

`render()` toont items op belts en de chest-teller. Buiten de trainingsloop
houden — het is een Python-loop over H×W.

Voor "waarom beweegt dit item niet": print `sim.front[0].reshape(H, W)` en
kijk of de doelcel is wat je denkt.

## Klaar?

- [ ] `python -m pytest` groen
- [ ] `python scripts/demo.py` geeft nog steeds 35 platen — of je legt uit
      waarom het getal terecht veranderd is en werkt `docs/FINDINGS.md` bij
- [ ] `python -m factosim.bench` — doorvoer niet significant gezakt
- [ ] Nieuwe test voor het gewijzigde gedrag
- [ ] `docs/ARCHITECTURE.md` bijgewerkt als het ontwerp veranderde
