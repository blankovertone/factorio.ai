# TODO — Factorio.AI

**Laatste update:** 2026-08-05
**Status:** 🔄 Fase 1 — eerste PPO op t1
**Einddoel:** raketlancering in Factorio 1.1 (DEC-06, DEC-07)

Fasering en het waarom van de volgorde: [`docs/ROADMAP.md`](../docs/ROADMAP.md).
Cijfers en baselines: [`docs/FINDINGS.md`](../docs/FINDINGS.md).

---

## ✅ AFGEROND

### Fase 0 — simulator + environment
- [x] Gevectoriseerde simulator (belts, drills, inserters, furnaces, assemblers, chests)
- [x] Batched env-wrapper (obs / actie / reward)
- [x] Curriculum t1 t/m t4
- [x] ASCII-render voor debug
- [x] Doorvoerbenchmark + random baseline
- [x] Handmatige keten valideert end-to-end (F1)
- [x] Baselines gemeten en gereproduceerd (F2, F3)

### Projectsetup (2026-08-05)
- [x] Losse `.py` in package `factosim/` gezet — relatieve imports werkten niet vanuit root
- [x] `.claude/` (commands, rules, skills) en `.context/` aangemaakt
- [x] Docs gesplitst: ARCHITECTURE / FINDINGS / ROADMAP / FACTORIO-DATA
- [x] `requirements.txt`, `pyproject.toml`, `.gitignore`

### Tests (2026-08-05) — 39 groen (F4)
- [x] `test_sim.py` (23): belt-transport, blokkeren, rand, samenvloeien,
      keten-fixed-point, plaatsingsregels, drill/furnace-productie,
      volle outputbuffer, inserter-recept + swingtijd, vectorisatie, reset
- [x] `test_env.py` (16): actieruimte, `decode()` als exacte inverse,
      illegale plaatsing, obs-vorm en -kanalen, first-item-bonus,
      episode-einde, alle 4 taken stapbaar, t1 aantoonbaar oplosbaar
- [x] `python -m pytest` groen, opgenomen in `/bench`

---

## 🚨 PRIORITEIT 1 — fundering

### Bekende zwakke plekken om na te lopen
- [ ] Belt-fixed-point: `H + W` iteraties — bewijs of tegenvoorbeeld dat dat altijd genoeg is
- [ ] Volle belt-lus beweegt niet (bekend, zie ARCHITECTURE §6) — test die dit vastlegt als *bedoeld* gedrag
- [ ] `place()` roept `_refresh_targets()` aan per call → O(N·H·W) per plaatsing; meten of dat in de trainingsloop pijn doet
- [ ] **Profileren waar de tijd echt zit.** F8 laat zien dat een 15–18 %
      snellere simulatie nauwelijks doorwerkt in de env-loop — `observe()`
      bouwt elke stap een `(N, 17, H, W)`-array en is mogelijk net zo duur
      als `sim.py`. Meten vóór er iets geoptimaliseerd wordt
- [ ] Belt met capaciteit 1 per tegel: bepalen of dat de doorvoerverhoudingen
      genoeg verstoort om al in fase 2 op te lossen

---

## 🔄 PRIORITEIT 2 — eerste PPO op t1

### GitHub (DEC-11) — privé repo, SSH
- [x] Remote gezet: `git@github.com:blankovertone/factorio.ai.git`
- [ ] **Op de thuis-PC:** SSH-key opzetten en `git push -u origin main`.
      Vanaf de laptop kan het niet (geen key) — commits reizen via OneDrive
- [ ] Controleren dat de repo op github.com privé staat

### Laptop — klaar
- [x] Native ARM64 Python 3.12.10 (de systeem-Python bleek x64 onder emulatie)
- [x] `.venv-werk` als junction naar `C:\venvs\factosim-werk`, buiten OneDrive
- [x] `python -m pytest` groen, demo 35 platen, bench opnieuw gemeten (F8)

### Trainings-PC opzetten (RTX 5080 + Intel, DEC-05)
- [ ] `.venv` aanmaken (x64), als junction naar `C:\venvs\factosim-pc`
- [ ] torch met CUDA installeren (`--index-url .../cu124`), `torch.cuda.is_available()` checken
- [ ] `python -m pytest` groen op die machine
- [ ] `python -m factosim.bench` opnieuw draaien — F2, F6 en F7 zijn laptop-cijfers

### PPO
- [x] `factosim/agents/random_agent.py` — random policy achter dezelfde interface als een leerbare
- [ ] `factosim/agents/scripted.py` — scripted oplosser voor t1/t2 als bovengrens-referentie
- [ ] `factosim/train/ppo.py` — CleanRL-stijl PPO, kleine CNN (2 conv-lagen)
- [ ] `scripts/train.py` — CLI: taak, seed, stappen, `--out` (default buiten
      OneDrive, anders sync je gigabytes aan checkpoints)
- [ ] Rollout-buffer die de batched env direct indexeert (geen VecEnv-wrapper)
- [ ] Commit-hash meeschrijven in `config.json` per run
- [ ] Eerste run op t1, 3 seeds
- [ ] Resultaat in `experiments/` + regel in `docs/FINDINGS.md` §F5
- [ ] **SC1**: t1 structureel boven 0,309 % random baseline

### Eerste experiment (goedkoop, doe dit vroeg)
- [ ] `settle_ticks` 600 vs 100 op t1, 3 seeds — F7 laat zien dat het
      leersignaal identiek blijft maar 3,4× sneller draait. Wint 100, dan
      itereert heel fase 1 ruim 3× sneller. Let op: de reward-schaal
      verandert wel, dus het is een experiment en geen instelling

---

## ⏳ PRIORITEIT 3 — curriculum (fase 2)

- [ ] Gefactoriseerde actie-head (cel / type / richting)
- [ ] Checkpoint laden + opslaan, encoder los van de head
- [ ] Transfer-experiment: t2-vanaf-t1 vs t2-from-scratch, zelfde seeds
- [ ] Curriculum-runner t1 → t2 → t3 → t4
- [ ] **SC2** transfer aantoonbaar · **SC4** t4 opgelost

---

## 📋 DOORLOPEND

- [ ] `docs/FINDINGS.md` bijwerken na elke meting (ook negatieve)
- [ ] `.context/JOURNAL.md` aan het eind van elke sessie (`/session-end`)
- [ ] Beslissingen als DEC-xx in `decisions.md`
- [ ] Bij elke wijziging in `sim.py`: test erbij, `python -m pytest` groen

---

## 🎯 NEXT ACTIONS

1. Op de thuis-PC: SSH-key, eerste push
2. Trainings-PC: `.venv` (x64), torch met CUDA, tests groen, bench opnieuw
3. PPO-skelet schrijven en op t1 zetten
4. `settle_ticks`-experiment (goedkoop, versnelt al het werk erna)

---

**Conventies:** 🚨 kritiek · 🔄 bezig · ✅ afgerond · ⏳ gepland · 💡 idee.
Geen tijdsinschattingen tenzij expliciet gevraagd.
