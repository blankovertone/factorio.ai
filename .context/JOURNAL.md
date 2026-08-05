# Journal — Factorio.AI

Werklog per dag. Nieuwste bovenaan.

**Gerelateerd:** [todo.md](todo.md) · [session_handoff.md](session_handoff.md) ·
[decisions.md](decisions.md)

---

## 2026-08-05 — Sessie 1: projectsetup

### Work completed
- Bestaande code gelezen: `sim.py`, `env.py`, `tasks.py`, `render.py`,
  `bench.py`, `demo.py` + README
- Vastgesteld dat de code niet uitvoerbaar was zoals hij stond: relatieve
  imports zonder package → verplaatst naar `factosim/` (DEC-02)
- `scripts/demo.py` en `scripts/baselines.py` losgetrokken van de package
- Alle drie de entry points gedraaid en gevalideerd tegen de README-claims:
  demo geeft 35 platen, baselines geven t1 0,309 % / t2 0,016 % / t3 0 % /
  t4 0 % — exact reproduceerbaar
- Projectstructuur opgezet: `.claude/` (commands, rules, skills),
  `.context/`, `docs/`, `tests/`, `experiments/`
- README opgeknipt: overzicht in README, detail in
  `docs/ARCHITECTURE.md`, `docs/FINDINGS.md`, `docs/ROADMAP.md`,
  `docs/FACTORIO-DATA.md` (DEC-04)
- **Testsuite geschreven en groen: 39 tests** (23 op `sim.py`, 16 op
  `env.py` + taken). Geen bugs gevonden — het bestaande gedrag is nu
  vastgelegd, inclusief twee dingen die eerder aannames waren: de
  deterministische tiebreak bij samenvloeiende belts (laagste bron-index
  wint) en dat t1 daadwerkelijk oplosbaar is met één belt op (7,5)

### Environment & installations
| Tool | Versie | Locatie | Doel |
|---|---|---|---|
| Python | 3.11.9 | systeem | runtime |
| numpy | 2.3.4 | systeem | simulator |
| pytest | 8.x (deze sessie geïnstalleerd) | systeem | tests |
| torch | ❌ niet geïnstalleerd | — | PPO fase 1 |

⚠️ `pytest.exe` staat niet op PATH op deze machine — gebruik
`python -m pytest`.

**Hardware:** Snapdragon X Elite X1E80100, 12 cores, ARM64, Adreno X1-85 GPU.
Geen CUDA. Dit is relevant voor Q1.

### Meetresultaten
Doorvoer 0,20–0,28 M env-ticks/s (vlak van 256 tot 4096 envs) — zie F2 in
[`docs/FINDINGS.md`](../docs/FINDINGS.md). Baselines per taak: F3.
Testsuite: F4.

### Decisions made
- DEC-01 curriculum t1→t4 is verplicht (volgt uit F3)
- DEC-02 code naar package `factosim/`
- DEC-03 numpy blijft referentie-implementatie
- DEC-04 docs gesplitst per bron

### Blockers / issues
- Q1: onduidelijk waar de training gaat draaien — deze machine heeft geen
  CUDA. Blokkeert het inrichten van de PPO-stap.

### Next steps
- [ ] Open vragen Q1–Q5 beantwoorden
- [ ] Trainingsplatform kiezen, torch installeren
- [ ] PPO-skelet op t1

---

## Template voor nieuwe dagen

```markdown
## YYYY-MM-DD — Sessie N: [onderwerp]

### Work completed
-

### Environment & installations
| Tool | Versie | Locatie | Doel |
|---|---|---|---|

### Meetresultaten
- (verwijs naar docs/FINDINGS.md; geen cijfers dupliceren)

### Decisions made
- DEC-xx:

### Blockers / issues
-

### Next steps
- [ ]
```

---

## Archief

*Oudere entries worden hier maandelijks naartoe verplaatst.*
