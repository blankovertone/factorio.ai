# TODO — Factorio.AI

**Laatste update:** 2026-08-06 (sessie 4)
**Status:** ✅ Fase 1 — SC1 gehaald (F5.1), sim geijkt tegen het echte spel
(F9). Volgende: SC1 opnieuw meten op v2, dan Q9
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

### Tests — 86 groen (F4). Was 39 op 2026-08-05, 50 na de PPO-sessie
- [x] `test_sim.py` (23): belt-transport, blokkeren, rand, samenvloeien,
      keten-fixed-point, plaatsingsregels, drill/furnace-productie,
      volle outputbuffer, inserter-recept + swingtijd, vectorisatie, reset
- [x] `test_env.py` (16): actieruimte, `decode()` als exacte inverse,
      illegale plaatsing, obs-vorm en -kanalen, first-item-bonus,
      episode-einde, alle 4 taken stapbaar, t1 aantoonbaar oplosbaar
- [x] `python -m pytest` groen, opgenomen in `/bench`

---

## 🚨 PRIORITEIT 1 — herstellen wat de nakijkronde brak

De sim en de env zijn geijkt tegen Factorio 1.1 (F9, DEC-12/13/14). Alles
hieronder volgt daaruit en moet vóór fase 2 af zijn — anders vergelijk je
fase 2 met een baseline uit een andere wereld.

### De v2-migratie afmaken — op de trainings-PC
- [ ] **Migratie draaien en verifiëren.** De gewichtsomzetting is geschreven
      maar **nooit uitgevoerd**: de laptop heeft geen torch. De
      actie-afbeelding is wel volledig getest (`tests/test_migrate.py`).
      ```powershell
      python -m factosim.train.migrate experiments/runs/2026-08-05-t1_gap/seed0/checkpoint.pt
      ```
      Verwachting: de gemigreerde policy houdt `frac_nonzero` ≈ 1,000. Zakt
      hij in, dan zit de fout in de gewichten, niet in de map
- [ ] **SC1 opnieuw meten op v2** — 3 seeds, 500k. Het oude resultaat staat
      op een andere actieruimte, observatie en klok, dus het is geen geldig
      vergelijkingspunt meer voor fase 2. Nieuwe vloer: t1 random 0,540 %
- [ ] `docs/CURRICULUM.md` statustabel bijwerken zodra dat er is

### Gevolgen van de ijking die nog uitstaan
- [ ] **t2 heeft geen gradient meer** (F3): 0 van 40 960 potjes, tegen
      0,016 % daarvoor. De sluiproute `drill → inserter → chest` was het
      enige toeval waar t2 op dreef en die bestaat in Factorio niet.
      Warm start vanaf t1 is daar nu een **voorwaarde**, geen versnelling.
      Bepalen of dat het curriculum verandert of alleen bevestigt
- [ ] **`illegal_rate` opnieuw meten** nu de klaar-actie bestaat (F10).
      Daarna pas beslissen over `illegal_penalty`
- [ ] PC-cijfers voor F2/F6/F7 — nog steeds van de laptop

### Nakijkronde afmaken
- [ ] **§9 van `docs/SPELREGELS.md`** — de nakijklijst V1–V10 heeft nog geen
      oordeel van Koen. Die bepaalt de volgorde van fase 3 en 4
- [ ] **Assembler en tandwiel uit de scope?** Voorstel van Koen: de eerste
      test terugbrengen tot drill → belt → inserter → chest. t1 ís dat al,
      maar de assembler wordt door **geen enkele taak** gebruikt (N8) en
      kost wel actieruimte en observatiekanalen. Overwegen om hem te
      schrappen tot er een tandwiel-taak is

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
- [x] **Op de trainings-PC:** SSH-key opgezet en `git push -u origin main`
      gedaan (2026-08-06). `main` volgt `origin/main`
- [ ] Vanaf de laptop kan het nog niet (geen key) — commits reizen via
      OneDrive naar de trainings-PC, die pusht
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
- [x] **Q11 — layout-viewer** (DEC-12): `scripts/trace_episode.py` geeft
      een schaakbord in de terminal én een zelfstandige HTML met schuifbalk
      over de bouwstappen. Beide uit dezelfde trace, dus ze kunnen niet
      uiteenlopen. Geen sprites (auteursrechtelijk, en minder leesbaar)
- [ ] **Q10 — entiteitsgroottes**: 1×1 in de sim vs 3×3 drill / 2×2 furnace
      / 3×3 assembler. Na de nakijkronde scherper: één actie plaatst de hele
      footprint (dus de actieruimte groeit niet), de plaatsingsregel wordt
      "alle footprint-tegels vrij + minstens één hoek op erts", en het
      ertsveld moet mee naar 3×3. Lost F5.2 **niet** op — dat is een
      kostenprobleem, geen geometrieprobleem. Zie N1/N4/N7/N10/N15
- [ ] Q9 beantwoorden — coördinaat of concept? Evalueer de t1-checkpoint met
      het gat op een andere positie. Goedkoop, en het bepaalt of er een t1b
      moet komen vóór t2 (zie `docs/CURRICULUM.md`)
- [ ] `illegal_penalty` — **niet verhogen tot de nieuwe `illegal_rate`
      gemeten is** (F10). De boete is verwaarloosbaar (0,2 % van de
      beloning), maar de hoge illegal_rate is waarschijnlijk een agent die
      zijn zet herhaalt omdat hij niet kon zeggen dat hij klaar was. Die
      actie bestaat nu wel — eerst meten wat er overblijft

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

1. **Op de trainings-PC:** migratie draaien en verifiëren, dan SC1 opnieuw
   meten op v2. Zonder dat is er geen geldig vergelijkingspunt voor fase 2
2. §9 van `SPELREGELS.md` afmaken — V1–V10 wachten op je oordeel
3. Q9: t1-checkpoint evalueren met het gat elders — coördinaat of concept?
4. `settle_ticks`-experiment 600 vs 100 (goedkoop, versnelt al het werk erna)
5. Fase 2 starten: gefactoriseerde actie-head, dan t2 met warm start
   (nu verplicht — t2 heeft geen eigen gradient meer, F3)

---

**Conventies:** 🚨 kritiek · 🔄 bezig · ✅ afgerond · ⏳ gepland · 💡 idee.
Geen tijdsinschattingen tenzij expliciet gevraagd.
