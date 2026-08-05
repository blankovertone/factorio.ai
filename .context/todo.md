# TODO — Factorio.AI

**Laatste update:** 2026-08-06
**Status:** ✅ Fase 1 — SC1 gehaald (F5.1). Volgende: Q9, dan fase 2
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

### Trainings-PC opzetten (RTX 5080 + Intel, DEC-05) — klaar
- [x] `.venv` (x64) in de projectmap, Python 3.12.10 — zelfde versie als de laptop
- [x] torch 2.13.0+cu130 — `sm_120` in `get_arch_list()`, capability `(12, 0)`.
      **Niet cu124**: die heeft geen Blackwell-support
- [x] tensorboard 2.21.0
- [x] `python -m pytest` groen (39) op die machine
- [x] `python -m factosim.bench` en `scripts/baselines.py` opnieuw gedraaid —
      baselines identiek aan F3, doorvoer hoger dan de laptop
- [ ] Nieuwe PC-cijfers vastleggen in `docs/FINDINGS.md` (F2/F6/F7 zijn laptop)

### PPO
- [x] `factosim/agents/random_agent.py` — random policy achter dezelfde interface als een leerbare
- [x] `factosim/agents/scripted.py` — bovengrens-referentie. Lost t1 **t/m t4**
      op (100 %), niet alleen t1/t2; 11 tests in `tests/test_agents.py`
- [x] `factosim/train/ppo.py` — CleanRL-stijl PPO, kleine CNN (2 conv-lagen)
- [x] `scripts/train.py` — CLI: taak, seeds, stappen, `--out` (default
      `experiments/runs/`, nu uitgesloten van de OneDrive-sync), `--smoke`
- [x] Rollout-buffer die de batched env direct indexeert (geen VecEnv-wrapper)
- [x] Commit-hash meeschrijven in `config.json` per run
- [x] **Eerste echte run op t1, 3 seeds** — 500k steps, 512 envs.
      frac_nonzero 1,000 ± 0,000, leermoment ~9k steps
- [x] Resultaat in `experiments/2026-08-05-t1_gap/` + `docs/FINDINGS.md` §F5.1–F5.3
- [x] **SC1 gehaald**: 1,000 tegen een random vloer van 0,341 %
- [ ] **Runmap-naam met tijd** — `train.py:142` maakt `<datum>-<taak>`, dus
      een tweede run van dezelfde taak op dezelfde dag overschrijft
      `seed*/checkpoint.pt` en `config.json`. `README.md` blijft juist staan
      (`train.py:177`), dus je krijgt nieuwe cijfers met een oude conclusie.
      Voorstel: `%Y-%m-%d-%H%M` in de mapnaam, plus weigeren te schrijven in
      een bestaande niet-lege runmap
- [ ] **Q11 — layout-viewer**: grafische weergave van wat een checkpoint
      bouwt, zodat een resultaat visueel te controleren is in plaats van
      alleen via curves. Voorstel: `scripts/plot_layout.py` naast
      `plot_run.py`, matplotlib-raster, de 6 bouwstappen naast elkaar
- [ ] **Q10 — entiteitsgroottes**: 1×1 in de sim vs 3×3 drill / 2×2 furnace
      in het echte spel. Bepalen of dat in fase 3 (export mapt) of fase 4
      (sim krijgt echte groottes) landt. Raakt F5.2 direct
- [ ] Q9 beantwoorden — coördinaat of concept? Evalueer de t1-checkpoint met
      het gat op een andere positie. Goedkoop, en het bepaalt of er een t1b
      moet komen vóór t2 (zie `docs/CURRICULUM.md`)
- [ ] `illegal_penalty` te licht: de agent herhaalt zinloze zetten
      (illegal_rate 0,26–0,66). Onschadelijk op t1, risico vanaf t2 —
      experiment waard, niet stilletjes de constante veranderen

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

1. Q9: t1-checkpoint evalueren met het gat elders — coördinaat of concept?
2. `settle_ticks`-experiment 600 vs 100 (goedkoop, versnelt al het werk erna)
3. SSH-key op deze PC, eerste `git push -u origin main`
4. Fase 2 starten: gefactoriseerde actie-head, dan t2 met warm start

---

**Conventies:** 🚨 kritiek · 🔄 bezig · ✅ afgerond · ⏳ gepland · 💡 idee.
Geen tijdsinschattingen tenzij expliciet gevraagd.
