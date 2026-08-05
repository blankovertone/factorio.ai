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

**Remote:** `git@github.com:blankovertone/factorio.ai.git` (privé, SSH).
Gezet, maar **nog niets gepusht** — deze laptop heeft geen SSH-key
(`Permission denied (publickey)`). De key komt op de thuis-PC; die doet de
eerste push. Commits reizen tot dan via OneDrive.

### Sync tussen de machines (DEC-10, `docs/WORKFLOW.md`)
OneDrive doet de continue sync, git ongeveer één push per sessie. Twee
regels die daaruit volgen en makkelijk misgaan:

- **Twee venvs:** `.venv` = trainings-PC (x64), `.venv-werk` = laptop
  (ARM64). Beide als junction naar `C:\venvs\...`, dus buiten de
  OneDrive-sync — een venv is niet uitwisselbaar tussen architecturen.
- **Checkpoints buiten OneDrive.** Anders sync je gigabytes.
- **`.git/` moet juist wél syncen** — dat is hoe commits de thuis-PC
  bereiken.

---

## OPEN VRAGEN

Geen. Alles wat de koers bepaalde is beantwoord (DEC-01 t/m DEC-11).

---

## VOLGENDE STAPPEN

1. **Op de thuis-PC:** SSH-key opzetten, `git push -u origin main`
2. Trainings-PC: `.venv` (x64) buiten de OneDrive-sync, torch met CUDA,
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
- **Python laptop:** 3.12.10 **native ARM64** in `.venv-werk` (junction
  naar `C:\venvs\factosim-werk`), numpy 2.5.1, pytest 9.1.1. De
  systeem-Python is een x64-build onder emulatie — niet gebruiken (F8).

```powershell
.\.venv-werk\Scripts\Activate.ps1

python scripts/demo.py         # sanity check simulator -> 35 platen
python -m pytest               # 39 invarianten
python -m factosim.bench       # doorvoer
python scripts/baselines.py    # random baseline per taak
```

---

## BLOCKERS

- ⏳ Nog niets gepusht (geen SSH-key op de laptop). Zolang dat zo is leunt
  alles op OneDrive en is er geen tweede kopie van de geschiedenis. Eerste
  push vanaf de thuis-PC.

---

**Handoff compleet.**
