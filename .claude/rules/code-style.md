## Code-afspraken

### Vectorisatie is niet optioneel

De hele opzet staat of valt hiermee: **een Python-loop over de N-dimensie
is een bug**, geen stijlkwestie. Alle sim-arrays hebben vorm `(N, H, W)` en
elke operatie werkt op alle N tegelijk.

Wel toegestaan:
- Loops over de grid-diagonaal in een fixed-point (begrensd door `H + W`,
  werken nog steeds op alle N)
- Loops over een handvol entiteitstypes (`for kind, ticks, recipe in ...`)
- Alles in `render.py`, `tests/`, en scripts — die zitten niet in de
  hot path

Twijfel je? Meet het met `bench.py` voor en na.

### Simulator (`factosim/sim.py`)

- **Elke wijziging heeft een test.** Dit is de fundering; een stille
  regressie hier maakt elk trainingsresultaat waardeloos, en je merkt het
  pas weken later. Draai `python -m pytest` (39 tests) voor én na.
- **Deterministisch waar het kan.** Conflicten tussen belts worden opgelost
  met "laagste index wint", niet met een random tiebreak. Reproduceerbaar
  boven realistisch.
- **Bewuste versimpelingen documenteren** in `docs/ARCHITECTURE.md` §6.
  Een versimpeling die nergens staat is over een maand een bug.
- **Geen nieuwe entiteit zonder use case** in de roadmap.

### Environment (`factosim/env.py`)

- Reward-shaping is een experiment, geen implementatiedetail — verandering
  gaat via `.claude/commands/experiment.md`, met baseline.
- Obs-kanalen toevoegen breekt bestaande checkpoints. Noteer het in de
  changelog en in de experimentconfig.

### Algemeen

- Nederlands in docstrings en commentaar (consistent met wat er staat),
  Engels voor identifiers
- Type hints waar ze helpen, niet overal
- Commentaar legt uit **waarom**, niet wat — de code zegt al wat
- Geen dependencies erbij zonder reden; numpy + torch is het doel, niet een
  framework-stack
- Nieuwe runbare dingen in `scripts/`, herbruikbare logica in `factosim/`

### Seeds & reproduceerbaarheid

- Elke run legt zijn seed vast en schrijft die weg in de config
- `Config.seed` stuurt de simulator, de rng van de policy is apart —
  beide vastleggen
- Resultaat zonder seed = geen resultaat
