# SESSION HANDOFF — richting vastgelegd + git

**Datum:** 2026-08-05
**Status:** ✅ Setup compleet, tests groen, koers vastgelegd
**Volgende actie:** git-remote kiezen (Q6), dan trainings-PC opzetten

---

## SAMENVATTING

Twee sessies op één dag. Sessie 1: bestaande factosim-code in een werkende
package gezet, alle README-claims nagemeten, testsuite (39 tests) gebouwd,
projectinfrastructuur opgezet. Sessie 2: Q1–Q5 beantwoord → DEC-05 t/m
DEC-09, roadmap herschreven rond het echte einddoel (raketlancering in
Factorio 1.1), trainingsbudget gemeten, git-repo aangemaakt.

---

## DE KOERS, KORT

**Einddoel:** een neuraal netwerk dat Factorio 1.1 uitspeelt door een raket
te lanceren (DEC-06, DEC-07). factosim is het leertraject ernaartoe, geen
doel op zich.

**Nu (fase 1):** leert het systeem überhaupt van startpositie naar
eindpositie? Eén PPO-policy die t1 beter doet dan 0,309 %. Niets meer.

**Trainen gebeurt op een aparte PC** met RTX 5080 + Intel CPU (DEC-05).
Deze laptop (ARM64, geen CUDA) blijft ontwikkel- en debugmachine — dat kan
prima, factosim heeft geen GPU nodig.

**Factorio hoeft nergens geïnstalleerd te zijn** tot fase 3.

---

## STAND VAN ZAKEN

### Gevalideerd
| Wat | Commando | Resultaat |
|---|---|---|
| Keten end-to-end | `python scripts/demo.py` | 35 platen ✅ |
| Invarianten | `python -m pytest` | 39 passed ✅ |
| Doorvoer | `python -m factosim.bench` | 0,26–0,28 M env-ticks/s ✅ |
| Baselines | `python scripts/baselines.py` | t1 0,309 % / t2 0,016 % / t3 0 % / t4 0 % ✅ |

### Git
Lokale repo, branch `main`. `.gitattributes` zet line endings op LF zodat
laptop en trainings-PC niet elk bestand als gewijzigd zien.
`.claude/settings.local.json` staat bewust niet in de repo.

**Remote: privé GitHub-repo (DEC-11), nog aan te maken.** GCM is al
geconfigureerd — browser-auth bij de eerste push, geen SSH-key nodig.

### Sync tussen de machines (DEC-10, `docs/WORKFLOW.md`)
OneDrive doet de continue sync, git ongeveer één push per sessie. Twee
regels die daaruit volgen en makkelijk misgaan:

- **Venv buiten de projectmap.** Laptop is ARM64, PC is x64 — een venv is
  niet uitwisselbaar, en OneDrive zou hem meesturen.
- **Checkpoints buiten OneDrive.** Anders sync je gigabytes.

---

## OPEN VRAGEN

Geen. Alles wat de koers bepaalde is beantwoord (DEC-01 t/m DEC-11).

---

## VOLGENDE STAPPEN

1. **Handmatig:** privé repo aanmaken op github.com, leeg (niets
   aanvinken). Daarna `git remote add origin` + `git push -u origin main`
2. Trainings-PC: venv buiten de map, torch met CUDA,
   `python -m pytest` groen, `bench.py` opnieuw — F2/F6/F7 zijn
   laptop-cijfers
3. PPO-skelet in `factosim/train/ppo.py`, eerste run op t1, 3 seeds
4. `settle_ticks`-experiment 600 vs 100 — goedkoop en versnelt al het werk
   erna met ruim 3× (F7)

---

## TECHNISCHE CONTEXT

- **Werkmap:** `C:\Users\koenv\OneDrive - Cronos\Claude\Factorio.AI`
- **Deze laptop:** Snapdragon X Elite X1E80100, 12 cores ARM64, geen CUDA
- **Trainings-PC:** RTX 5080 + Intel CPU (nog niet ingericht)
- **Python:** 3.11.9, numpy 2.3.4, pytest 8. Geen venv aangemaakt

```powershell
python scripts/demo.py         # sanity check simulator
python -m pytest               # 39 invarianten (niet `pytest` — niet op PATH)
python -m factosim.bench       # doorvoer
python scripts/baselines.py    # random baseline per taak
```

---

## BLOCKERS

- ⏳ De GitHub-repo bestaat nog niet, dus er is nog niets gepusht. Zolang
  dat zo is, leunt de sync volledig op OneDrive en is er geen tweede kopie
  van de geschiedenis.

---

**Handoff compleet.**
