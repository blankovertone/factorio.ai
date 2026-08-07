# Factorio.AI

Een neuraal netwerk dat leert Factorio te spelen — met als einddoel het
spel uitspelen door een **raket te lanceren** in Factorio 1.1.

Het traject ernaartoe begint klein: een eigen, gevectoriseerde
mini-Factorio waarin een agent eerst leert één werkende productieketen te
bouwen.

**Status:** 🔄 Fase 1 — simulator werkt en is gevalideerd; eerste smoke runs
gedraaid, nog geen trainingsresultaat over meerdere seeds
**Laatst bijgewerkt:** 2026-08-07

> Je hebt **geen Factorio-installatie** nodig om dit te draaien. `factosim`
> is pure numpy. Het spel komt pas in beeld bij fase 3 (blueprints
> valideren) en fase 4 (`--dump-data` voor echte constanten).

---

## Waarom een eigen simulator

Alle N werelden staan in één array van vorm `(N, H, W)` en worden in één
klap gestapt — geen `SubprocVecEnv`, geen 20 processen, geen
straggler-probleem. Eén tick voor 4096 werelden kost evenveel numpy-calls
als één tick voor 1 wereld.

Ontwerp en bewuste versimpelingen: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Quick start

```powershell
# .venv = trainings-PC (x64), .venv-werk = laptop (ARM64).
# Beide uitgesloten van OneDrive-sync -- zie docs/WORKFLOW.md.
python -m venv .venv-werk
.\.venv-werk\Scripts\Activate.ps1
pip install -r requirements.txt

python scripts/demo.py         # handgebouwde keten -> 24 platen (referentie F1)
python -m pytest               # simulator- en env-invarianten
python -m factosim.bench       # doorvoer + vloer-baseline
python scripts/baselines.py    # random baseline per curriculum-task
python scripts/traces_ladder.py  # elke task als HTML + index om na te kijken
python scripts/trace_episode.py  # een episode als schaakbord + HTML-viewer
python scripts/train.py --smoke --task B.001    # korte trainingslus
python scripts/train.py --task B.002 --init <runmap>   # met warm start
```

---

## Navigatie

| Waar | Wat |
|---|---|
| [`CLAUDE.md`](CLAUDE.md) | Projectcontext, scope, werkprincipes |
| [`.context/todo.md`](.context/todo.md) | Wat er open staat, volgende actie bovenaan |
| [`.context/JOURNAL.md`](.context/JOURNAL.md) | Wat er gebeurd is, per sessie |
| [`docs/SPELREGELS.md`](docs/SPELREGELS.md) | De spelregels in gewone taal + nakijklijst tegen het echte spel |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Fasering en volgende stappen |
| [`docs/WORKFLOW.md`](docs/WORKFLOW.md) | Werken op laptop + trainings-PC (OneDrive + git) |
| [`docs/FINDINGS.md`](docs/FINDINGS.md) | Meetresultaten (baselines, doorvoer) |
| [`docs/METRICS.md`](docs/METRICS.md) | Begrippen: hoe lees je een trainingsrun |
| [`docs/CURRICULUM.md`](docs/CURRICULUM.md) | De ladder B.001→B.013: wat elke task vraagt en hoe ver we staan |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Simulator-ontwerp + versimpelingen |
| [`docs/FACTORIO-DATA.md`](docs/FACTORIO-DATA.md) | Echte spelconstanten uit `data.raw` |
| [`.context/decisions.md`](.context/decisions.md) | Beslissingen (DEC-xx) |

---

## Code

| Bestand | Wat |
|---|---|
| `factosim/sim.py` | de simulator: belts, inserters, drills, furnaces, assemblers, chests |
| `factosim/env.py` | batched gym-achtige wrapper: observaties, acties, reward |
| `factosim/tasks.py` | curriculum-tasks B.001 t/m B.013 |
| `factosim/render.py` | ASCII-render (debug, buiten de trainingsloop) |
| `factosim/bench.py` | doorvoermeting + random baseline |
| `factosim/agents/` | policies (random, scripted, leerbaar) |
| `factosim/train/` | PPO en trainingsloop |
| `scripts/` | runbare scripts (demo, baselines, training, export) |
| `tests/` | pytest — invarianten van de simulator |

---

## Wat er al werkt

Handmatig gebouwde keten drill → belt → inserter → furnace → inserter →
chest levert na 1200 ticks 24 platen. De simulator klopt dus in elk geval
op dat pad. De drill beslaat 3×3 tegels en de furnace 2×2, net als in het
spel.

```
       0   1   2   3   4   5   6   7   8   9  10  11
  4   .  D>. b>. b>. b>o b>. b>. i>. F>. i>. C .  .
  5   .   :   :   .   .   .   .   .   .   .   .   .

tick 1200   kist: plaat=24
```

Cel = `[entiteit][richting][inhoud]`. Uitleg van elke regel die de simulator
speelt, met een nakijklijst tegen het echte spel:
[`docs/SPELREGELS.md`](docs/SPELREGELS.md).

---

## De resultaten die het plan bepalen

1. **Random bouwen scoort exact nul op een leeg grid**, en op vier van de
   dertien tasks ook binnen het curriculum. Reward altijd nul = gradient nul
   = leert per definitie niets. De ladder B.001 → B.013 is daarmee geen
   voorkeur maar een noodzaak, en warm start geen versnelling maar een
   voorwaarde.
2. **Doorvoer in pure numpy is ~0,25M env-ticks/s** en is compute-bound.
   Bruikbaar om alles te debuggen; een Rust/numba-herschrijving is pas het
   werk waard als de logica vaststaat.
3. **Trainen kan nu al**: ~32 min per 1M env-steps op B.001 (laptop), en er
   ligt nog 3,4× gratis snelheid in `settle_ticks` voordat een herschrijving
   nodig is.

Cijfers en meetopzet: [`docs/FINDINGS.md`](docs/FINDINGS.md).

---

## Licentie / assets

Sprites uit `data/base/graphics/` van het echte spel zijn auteursrechtelijk
beschermd — prima voor eigen gebruik, niet mee in een publieke repo.
