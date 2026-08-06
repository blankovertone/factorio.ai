# CHANGELOG — Factorio.AI

Noemenswaardige wijzigingen, nieuwste bovenaan. Datums als YYYY-MM-DD.

---

## [2026-08-06] — Curriculum herbouwd als basisladder (B.001 … B.013)

Aanleiding is F11: de policy die de eerste taak "haalde" bleek een coördinaat
gememoriseerd te hebben in plaats van te zoeken. Het curriculum isoleert nu
één component per trede, met vast en variabel als aparte assen (DEC-15).

### Added
- `factosim/tasks.py` — **parametrische keten** (`_keten`): drill op het
  ertsveld → omhoog of omlaag naar de rij van de kist → horizontaal naar de
  inserter. Vectorieel, geen loop over N. Met gelijke rijen bit-identiek aan
  de oude vaste layout, vastgelegd in een test
- **B.001 t/m B.013** — dertien tredes, vloer en plafond gemeten (F13)
- `scripts/traces_ladder.py` — traces per trede + `experiments/traces/index.html`
- `scripts/q9_gap.py` — de Q9-meting (wordt `E.001`)
- `docs/SPELREGELS.md` **N18** — een inserter kan in de sim niet op de grond
  leggen; Koens inserter-ketting bestaat hier niet
- 61 tests erbij (86 → 154)

### Changed
- **`factosim/agents/scripted.py`** volgt het doelplan dat de trede zelf
  achterlaat, in plaats van een hardgecodeerde keten. Er is nu geen tweede
  kopie van de layout die kan afwijken
- `docs/CURRICULUM.md` volledig herschreven rond de B-ladder, inclusief de
  werkverdeling (specificeren → tonen → goedkeuren → bouwen)
- `scripts/trace_episode.py` toonde de startpositie door nog eens te
  resetten; bij een trede met variatie is dat een ándere wereld dan de trace
- Statustabellen verwijzen naar F-nummers in plaats van cijfers te herhalen

### Removed
- `t2_belt`, `t3_smelt`, `t4_scratch`; `t1_gap` → `b001`
- 487 MB checkpoints: de smoke-run en de drie v1-bestanden (de v2's blijven)
- De oude traces van t1/t2/t3

### Deprecated
- **DEC-01** (curriculum t1→t4) — de redenering blijft geldig, de concrete
  volgorde is vervangen door DEC-15

---

## [2026-08-06] — Nakijkronde tegen het echte spel; sim en env geijkt

De simulator is regel voor regel nagelopen door iemand die Factorio kent.
Dat leverde twee echte bugs op, drie verkeerde constanten en drie
ontbrekende mogelijkheden. Alles vastgelegd als N1–N17 in
`docs/SPELREGELS.md` §10.

### Added
- `docs/SPELREGELS.md` — alle 47 regels van de simulator in gewone taal,
  met per regel het oordeel van de nakijkronde en een nakijklijst V1–V10
- `factosim/explain.py` — acties en celtoestand in mensentaal;
  schaakbordweergave met rij- en kolomnummers
- `factosim/trace.py` + `factosim/viewer.py` + `scripts/trace_episode.py` —
  één episode vastleggen en tonen: ASCII in de terminal, zelfstandige HTML
  met schuifbalk over de bouwstappen
- `factosim/train/migrate.py` — v1-checkpoints omzetten naar v2
- `env.encode()` — tegenhanger van `decode()`, zodat niemand de
  actie-formule nog met de hand uitschrijft
- Een **klaar-actie** en een **beurtnummer-kanaal** in de observatie
- `experiments/traces/` — gecommit, klein genoeg om mee te reizen

### Changed — gedrag van de simulator
- **Een inserter kan niet langer uit een drill pakken** (N9). Gaf een keten
  van 3 tegels die in Factorio niet bestaat
- **Bij samenvloeiende belts gaat de doorlopende voor** in plaats van de
  laagste index (N11)
- `furnace_ticks` 32 → 48, `inserter_ticks` 12 → 18,
  `assembler_ticks` 30 → 15 — geijkt tegen 1.1 (N5, N6, N8)

### Changed — formaat (breekt checkpoints)
- Actieruimte **3457 → 2162**: furnace, assembler en chest krijgen geen
  richting meer aangeboden, plus de klaar-actie erbij (N14, N16)
- Observatie **17 → 18 kanalen**: beurtnummer erbij; de richtingskanalen
  gelden nog alleen voor drill, belt en inserter
- `ScriptedAgent` zegt `KLAAR` in plaats van een no-op
- `factosim.train` importeert torch pas op aanvraag, zodat `migrate` ook
  werkt op een machine zonder torch

### Changed — meetwaarden
- **F1 herijkt: 35 → 23 platen.** Geen regressie maar een correctie
- Testsuite **50 → 86** invarianten

### Key findings
- factosim draait **4× sneller dan Factorio, uniform voor drill en belt** —
  dat is een tickrate, geen fout. De verhouding drill:belt klopte al exact
  (3,75 tegels tussen twee erts, in beide)
- De belt-**doorvoer** per lane klopt; de **capaciteit** niet (1 tegen 4
  items per tegel). Dat blijft V3 en is geen constante
- De hoge `illegal_rate` is waarschijnlijk geen te lage boete maar een
  agent die zijn zet herhaalt omdat hij niet kan zeggen dat hij klaar is

---

## [2026-08-06] — SC1 gehaald; meetgereedschap en curriculumdocument

### Added
- `docs/METRICS.md` — begrippen en metrieken: wat elk cijfer betekent en
  wat je per metriek wil zien
- `docs/CURRICULUM.md` — de ladder t1→t4 met statustabel, de assen van
  moeilijkheid, en wat het curriculum bewust níét test
- `scripts/plot_run.py` — trainingscurves uit `metrics.csv` naar
  `curves.png`, met berekende leerdrempel en leermoment
- `docs/FINDINGS.md` F5.1–F5.3 — het eerste trainingsresultaat
- `experiments/runs/2026-08-05-t1_gap/` — 3 seeds, config, curves, conclusie

### Changed
- `requirements.txt` — matplotlib van optioneel naar vereist
- `README.md` — METRICS en CURRICULUM in de navigatietabel
- `.context/todo.md` — SC1 afgevinkt, fase 1 op ✅

### Decisions
Geen nieuwe DEC. Vier open vragen erbij: **Q9** (leert t1 een coördinaat of
een concept), **Q10** (wanneer krijgen entiteiten echte groottes), **Q11**
(visuele verificatie van layouts), **Q12** (experimentadministratie synct
niet mee).

### Key findings
- **SC1 gehaald**: `frac_nonzero` 1,000 ± 0,000 over 3 seeds tegen een
  random vloer van 0,341 % (F5.1)
- De policy **verslaat de scripted referentie met factor 2** door zelf een
  tweede drill toe te voegen (F5.2) — `ScriptedAgent` is daarmee geen
  bovengrens meer op `mean_produced`
- De negatieve `explained_var` uit de smoke-run was een transiënt, geen
  defect: herstelt naar 0,81–0,88 over 500k steps (F5.3)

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
