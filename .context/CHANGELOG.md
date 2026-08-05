# CHANGELOG — Factorio.AI

Noemenswaardige wijzigingen, nieuwste bovenaan. Datums als YYYY-MM-DD.

---

## [2026-08-05] — Native ARM64 omgeving op de laptop

### Added
- `.venv-werk` — native ARM64 Python 3.12.10, junction naar
  `C:\venvs\factosim-werk` zodat de venv buiten de OneDrive-sync valt
- `docs/FINDINGS.md` F8 — emulatie vs native gemeten
- `docs/WORKFLOW.md` — uitsluitingslijst per map, en de setup-commando's
  voor beide machines

### Key findings
- De systeem-Python was een **x64-build onder Prism-emulatie** op een
  ARM64-machine
- Native ARM64 geeft +15–18 % op de pure simulatie, maar nauwelijks op de
  volledige env-loop — aanwijzing dat `observe()` net zo'n knelpunt is als
  `sim.py`. Profileren staat nu in de todo
- Metingen F2/F6/F7 blijven geldig als "gemeten onder emulatie"; de
  baselines (F3) en tests (F4) zijn architectuur-onafhankelijk

---

## [2026-08-05] — Werkwijze op twee machines

### Added
- `docs/WORKFLOW.md` — laptop + trainings-PC, OneDrive naast git, en de
  twee valkuilen die daaruit volgen (venv-architectuur, artefactgrootte)

### Changed
- `README.md` en `requirements.txt` — venv-instructie wijst nu naar een pad
  buiten de projectmap
- `.context/todo.md` — GitHub-stappen en `--out`-flag voor `train.py`

### Decisions
- **DEC-10** map blijft in OneDrive; git synct ongeveer één keer per sessie
- **DEC-11** privé GitHub-repo via SSH; push gebeurt vanaf de thuis-PC

### Key findings
- Een venv is niet uitwisselbaar tussen de ARM64-laptop en de x64-PC, en
  OneDrive zou hem meesturen — vandaar `.venv` (x64) en `.venv-werk`
  (ARM64), beide uit de sync
- De laptop heeft geen SSH-key: committen kan wel, pushen niet

---

## [2026-08-05] — Koers vastgelegd + git

### Added
- `.gitattributes` — LF line endings, zodat laptop en trainings-PC niet
  elk bestand als gewijzigd zien
- Git-repo (`main`, eerste commit `9234095`)
- `docs/FINDINGS.md` F6 (trainingsbudget) en F7 (`settle_ticks`)

### Changed
- `docs/ROADMAP.md` herschreven rond het echte einddoel: fase 4 (realisme),
  fase 5 (het echte spel) en fase 6 (de raket) zijn kernfases geworden
- `CLAUDE.md` — einddoel, scope en SC5 (raketlancering) toegevoegd
- `docs/FACTORIO-DATA.md` — vastgezet op 1.1, receptenpad naar de raket
- `.gitignore` — `.claude/settings.local.json` uitgesloten (machine-specifiek)

### Decisions
- **DEC-05** training op een aparte PC met RTX 5080 + Intel CPU
- **DEC-06** einddoel: neuraal netwerk dat het echte spel uitspeelt
- **DEC-07** Factorio 1.1 is de referentie; raketlancering = v1
- **DEC-08** geen numba/Rust in fase 1 — doorvoer is nu geen knelpunt
- **DEC-09** git-repo, code draait los van de machine

### Key findings
- F6: ~32 min per 1M env-steps op t1 (laptop) — trainen is haalbaar
- F7: `settle_ticks` 600→60 geeft 3,4× snelheid bij identiek leersignaal

---

## [2026-08-05] — Projectstructuur opgezet

### Added
- `CLAUDE.md` — projectcontext, scope, werkprincipes
- `.claude/commands/` — `/session-start`, `/session-end`, `/status`,
  `/bench`, `/experiment`
- `.claude/rules/` — response-style, verification, code-style,
  experiment-hygiene
- `.claude/skills/` — `factosim-dev`, `rl-experiment`
- `.context/` — todo, JOURNAL, decisions, session_handoff, CHANGELOG
- `docs/ARCHITECTURE.md`, `docs/FINDINGS.md`, `docs/ROADMAP.md`,
  `docs/FACTORIO-DATA.md`
- `factosim/__init__.py` met publieke API
- `factosim/agents/` en `factosim/train/` (nog leeg, met leesbare stubs)
- `scripts/baselines.py` — baseline-runner met CLI
- `tests/test_sim.py` (23 tests) en `tests/test_env.py` (16 tests) — 39 groen
- `experiments/` — structuur voor runs
- `requirements.txt`, `pyproject.toml`, `.gitignore`, `.claudeignore`

### Changed
- `sim.py`, `env.py`, `tasks.py`, `render.py`, `bench.py` verplaatst naar
  `factosim/` — relatieve imports werkten niet vanuit de root (DEC-02)
- `demo.py` → `scripts/demo.py`, expliciete imports i.p.v. `import *`
- `tasks.py`: `__main__`-blok eruit (naar `scripts/baselines.py`),
  `CURRICULUM` en `make()` erbij
- `README.md` teruggebracht tot overzicht + navigatie; detail naar `docs/`

### Fixed
- Het project was niet uitvoerbaar zoals het stond: `python -m factosim.bench`
  uit de README kon niet werken zonder package

### Decisions
- **DEC-01** curriculum t1→t4 is verplicht, geen voorkeur — volgt uit F3
- **DEC-02** code naar package `factosim/`
- **DEC-03** numpy blijft referentie-implementatie tot fase 4
- **DEC-04** docs gesplitst per bron (single source of truth)

### Key findings
- Alle README-claims gereproduceerd op deze machine: 35 platen, 0,26–0,28 M
  env-ticks/s, baselines t1 0,309 % / t2 0,016 % / t3 0 % / t4 0 %
- Testsuite vond geen bugs in de simulator; gedrag is nu vastgelegd (F4)
- Deze machine is ARM64 zonder CUDA — relevant voor het trainingsplatform (Q1)

---

## Template

```markdown
## [YYYY-MM-DD] — [titel]

### Added / Changed / Removed / Fixed
-

### Decisions
- **DEC-xx** —

### Key findings
- (verwijs naar docs/FINDINGS.md)
```
