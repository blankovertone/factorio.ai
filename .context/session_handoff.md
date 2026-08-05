# SESSION HANDOFF — projectsetup

**Datum:** 2026-08-05
**Status:** ✅ Setup compleet + tests groen, ⏳ geblokkeerd op Q1
**Volgende actie:** Q1–Q5 beantwoorden, dan PPO opzetten

---

## SAMENVATTING

Bestaande factosim-code gelezen, in een werkende package gezet, alle
claims uit de oude README zelf nagemeten en gereproduceerd, een testsuite
van 39 tests eromheen gebouwd (groen), en de project-infrastructuur
(`.claude/`, `.context/`, `docs/`, `tests/`, `experiments/`) opgezet.

---

## WAT ER VERANDERD IS

### Verplaatst
- `sim.py`, `env.py`, `tasks.py`, `render.py`, `bench.py` → `factosim/`
- `demo.py` → `scripts/demo.py`
- De `__main__`-baseline uit `tasks.py` → `scripts/baselines.py`

**Reden:** de bestanden gebruikten `from .sim import ...` maar er was geen
package. `python -m factosim.bench` uit de README kon niet werken. Zie DEC-02.

### Nieuw
- `CLAUDE.md`, `.claude/` (commands, rules, skills), `.context/`
- `docs/ARCHITECTURE.md`, `docs/FINDINGS.md`, `docs/ROADMAP.md`,
  `docs/FACTORIO-DATA.md`
- `factosim/agents/` (RandomAgent), `factosim/train/` (nog leeg, met
  ontwerpnotities), `experiments/`
- `tests/test_sim.py` (23) en `tests/test_env.py` (16) — allemaal groen
- `requirements.txt`, `pyproject.toml`, `.gitignore`, `.claudeignore`

### Ongewijzigd
De simulatielogica zelf. `sim.py` en `env.py` zijn alleen verplaatst, geen
regel gedrag aangeraakt. `tasks.py` kreeg er `CURRICULUM` en `make()` bij en
verloor zijn `__main__`-blok.

---

## GEVALIDEERD

| Wat | Commando | Resultaat |
|---|---|---|
| Keten werkt end-to-end | `python scripts/demo.py` | 35 platen na 1200 ticks ✅ |
| Invarianten | `python -m pytest` | 39 passed ✅ |
| Doorvoer | `python -m factosim.bench` | 0,26–0,28 M env-ticks/s ✅ |
| Baselines | `python scripts/baselines.py` | t1 0,309 % / t2 0,016 % / t3 0 % / t4 0 % ✅ |

Demo, doorvoer en baselines reproduceren de getallen uit de oorspronkelijke
README exact. De testsuite vond geen bugs — het bestaande gedrag is nu
vastgelegd zodat het niet stil kan wegdrijven.

---

## OPEN VRAGEN

Staan uitgeschreven in [`decisions.md`](decisions.md) — Q1 t/m Q5.
Q1 (waar draait de training) blokkeert fase 1.

---

## VOLGENDE STAPPEN

### Direct
1. Q1–Q5 beantwoorden — Q1 blokkeert de rest

### Daarna
2. Trainingsplatform inrichten, torch installeren
3. PPO-skelet in `factosim/train/ppo.py`, eerste run op t1
4. Zwakke plekken uit [todo.md](todo.md) prioriteit 1 nalopen (kan parallel)

---

## TECHNISCHE CONTEXT

- **Werkmap:** `C:\Users\koenv\OneDrive - Cronos\Claude\Factorio.AI`
- **Hardware:** Snapdragon X Elite X1E80100, 12 cores ARM64, geen CUDA
- **Python:** 3.11.9 systeem-install, numpy 2.3.4, pytest 8. Geen venv
  aangemaakt — `requirements.txt` staat klaar
- **Geen git repo.** Zie Q4

```powershell
python scripts/demo.py         # sanity check simulator
python -m pytest               # 39 invarianten (niet `pytest` — niet op PATH)
python -m factosim.bench       # doorvoer
python scripts/baselines.py    # random baseline per taak
```

---

## BLOCKERS

- ⏳ Q1 — trainingsplatform onbekend, blokkeert PPO

---

**Handoff compleet.**
