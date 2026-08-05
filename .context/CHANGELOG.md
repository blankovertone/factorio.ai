# CHANGELOG — Factorio.AI

Noemenswaardige wijzigingen, nieuwste bovenaan. Datums als YYYY-MM-DD.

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
