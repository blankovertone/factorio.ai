# Journal — Factorio.AI

Werklog per dag. Nieuwste bovenaan.

**Gerelateerd:** [todo.md](todo.md) · [session_handoff.md](session_handoff.md) ·
[decisions.md](decisions.md)

---

## 2026-08-05 — Sessie 2: richting vastgelegd, git-repo, trainingsbudget gemeten

### Work completed
- **Open vragen Q1–Q5 beantwoord** → DEC-05 t/m DEC-09. Kort:
  - Training op een aparte PC met RTX 5080 + Intel CPU (deze laptop blijft
    ontwikkelmachine)
  - Einddoel: neuraal netwerk dat Factorio 1.1 uitspeelt met een
    **raketlancering** — factosim is het leertraject, geen doel op zich
  - Referentie is Factorio 1.1; 2.0/2.1 met Space Age is v2
  - Git-repo aangemaakt, remote nog te kiezen
  - Geen numba/Rust in fase 1
- **`docs/ROADMAP.md` herschreven** rond de raket als eindpunt: fase 4
  (realisme: receptenboom, stroom, fluids, onderzoek), fase 5 (het echte
  spel via Lua-mod + RCON) en fase 6 (de raket) zijn nu kernfases in plaats
  van "richting". Afstand tot het doel expliciet benoemd.
- **Trainingsbudget gemeten** (F6) en een gratis 3,4× gevonden in
  `settle_ticks` (F7)
- `git init`, `.gitattributes` voor line endings, eerste commit
  `9234095`. `.claude/settings.local.json` bewust niet in de repo
  (machine-specifiek)
- Bevestigd: **factosim draait zonder Factorio-installatie**. Het spel is
  pas nodig vanaf fase 3

### Meetresultaten
- F6: ~32 min per 1M env-steps op t1, ~12–15 min op t3 (laptop)
- F7: `settle_ticks` 600→60 houdt `frac_nonzero` op exact 0,309 % maar
  gaat 3,4× sneller. Reward-schaal verandert wel → experiment, geen
  stille instelling

### Decisions made
- DEC-05 training op RTX 5080-PC
- DEC-06 einddoel is het echte spel uitspelen met een raket
- DEC-07 Factorio 1.1 is de referentie, raketlancering = v1
- DEC-08 geen numba in fase 1
- DEC-09 git-repo

### Vervolg dezelfde dag — Q6 t/m Q8 beantwoord
- **GitHub, privé** (DEC-11). GCM is al geïnstalleerd en als system
  credential helper geconfigureerd, dus geen SSH-key en geen `gh` CLI
  nodig — browser-auth bij de eerste push. Repo wordt handmatig
  aangemaakt.
- **Map blijft in OneDrive** (DEC-10): OneDrive doet de continue sync
  tussen de machines, git ongeveer één push per sessie.
- Daaruit volgden twee concrete valkuilen die nu vastgelegd zijn in
  `docs/WORKFLOW.md`:
  1. Een venv mag **niet** in de projectmap — laptop is ARM64, PC is x64,
     en OneDrive zou de verkeerde binaries meesturen
  2. Checkpoints/tensorboard horen buiten OneDrive, anders sync je GB's
- `docs/WORKFLOW.md` toegevoegd; README en requirements aangepast zodat de
  venv-instructie niet meer naar de projectmap wijst

- Remote gezet op `git@github.com:blankovertone/factorio.ai.git` (privé,
  SSH). Deze laptop heeft geen SSH-key — `ssh -T git@github.com` geeft
  `Permission denied (publickey)`. De key komt op de thuis-PC, die de
  eerste push doet. Bewust zo gelaten.
- Venv-conventie vastgelegd: `.venv` = trainings-PC (x64),
  `.venv-werk` = laptop (ARM64), beide uit de OneDrive-sync. `.gitignore`
  gebruikt nu `.venv*/`
- **Ontdekt dat de systeem-Python een x64-build onder emulatie was** op
  deze ARM64-machine. Native ARM64 Python 3.12.10 geïnstalleerd via winget
  en `.venv-werk` daarmee opgezet (echte map `C:\venvs\factosim-werk`,
  junction in het project — zo blijft hij buiten de OneDrive-sync)
- Beide omgevingen gemeten (F8): native is ~15–18 % sneller op de pure
  simulatie, maar de volledige env-loop is een wisselend beeld. Aanwijzing
  dat `observe()` net zo goed een knelpunt is als `sim.py`

### Blockers / issues
- Nog niets gepusht. Tot de eerste push vanaf de thuis-PC is OneDrive de
  enige kopie van de geschiedenis.

### Next steps
- [ ] Op de thuis-PC: SSH-key opzetten en `git push -u origin main`
- [ ] Trainings-PC: venv buiten de map, torch met CUDA, tests groen, bench opnieuw
- [ ] PPO-skelet op t1
- [ ] `settle_ticks`-experiment (600 vs 100, 3 seeds)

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
| Python (systeem) | 3.11.9 **x64 onder emulatie** | Microsoft Store | oude runtime, niet meer gebruiken |
| Python (venv) | 3.12.10 **native ARM64** | `%LOCALAPPDATA%\Programs\Python\Python312-arm64` | runtime laptop |
| numpy | 2.5.1 | `.venv-werk` | simulator |
| pytest | 9.1.1 | `.venv-werk` | tests |
| torch | ❌ niet geïnstalleerd | — | PPO fase 1, op de trainings-PC |

`.venv-werk` is een junction naar `C:\venvs\factosim-werk` — de echte map
staat buiten OneDrive. Activeren:
`.\.venv-werk\Scripts\Activate.ps1`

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
