# TODO — Factorio.AI

**Laatste update:** 2026-08-06 (sessie 5)
**Status:** 🔄 Fase 1 — curriculum herbouwd als basisladder B.001–B.013
(DEC-15). Q9 beantwoord en negatief: de policy memoriseerde een coördinaat
(F11). Nog niets getraind op v2.
**Volgende:** §PRIORITEIT 0 hieronder — thema's A t/m D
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

## 🚨 PRIORITEIT 0 — eerst dit (voorstel van Koen, 2026-08-07)

### Het palet: geef de agent per trede alleen de stukken die hij nodig heeft

**Het idee.** B.001 geeft alleen belts. De agent kán dan geen inserter
plaatsen, en moet de opzet dus met belts laten werken. Latere tredes geven
belt én inserter en laten hem zelf kiezen.

**De aanleiding is gemeten, niet bedacht.** De smoke run van 2026-08-07 loste
B.001 op met een **inserter** op (7,5) in plaats van een belt: die pakt van
de belt ervoor en zet neer op de belt erna, en overbrugt zo het gat. Werkt
prima -- 27 erts tegen 26 van de scripted agent -- maar het betekent dat
B.001 niet leert wat we dachten dat hij leerde.

**Mechaniek: action masking, geen kleinere actieruimte.** De policy houdt
zijn 2162 logits; wat niet in het palet zit gaat op `-inf` vóór het sampelen.
Zo blijft de netwerkvorm gelijk over alle tredes en blijft warm start werken.
Een andere actieruimte per trede zou elke overgang een migratie maken.

**Wat het oplevert** (B.001 met palet `{belt}`):

| | Nu | Met palet |
|---|---|---|
| Acties per beurt | 2162 | **578** |
| Kans de juiste te raken | 1 op 2161 | **1 op 577** |

3,7x kleiner, en dat werkt direct door in de random floor -- de grootheid die
volgens F13 bepaalt of een trede leerbaar is.

**Wat het NIET oplevert.** De meerzet-tredes worden er niet door gered:
B.004 vraagt ~6 juiste zetten, en 578 in plaats van 2162 maakt die kans nog
steeds astronomisch klein. B.004, B.005, B.012 en B.013 blijven warm start
nodig hebben.

**Wat het kost.**
- Alle floors opnieuw meten; `RandomAgent` moet het masker ook respecteren,
  anders vergelijk je met een andere vloer
- Je verliest een ontdekkingskanaal: die inserter-brug is geldig Factorio en
  creatiever dan het script. Vroeg sturen, later loslaten -- dat is de ruil
  die Koen voorstelt en die lijkt juist, maar het is een ruil

**Voorgestelde opzet:** het palet volgt uit de trede zelf -- wat de trede
weglaat, mag de agent plaatsen. B.001 laat een belt weg -> `{belt}`. B.012
laat belt en inserter weg -> `{belt, inserter}`. Verbreden wordt dan een
expliciete keuze en daarmee een echte as van moeilijkheid.

**Invariant die erbij hoort, als test:** het palet moet alles bevatten wat de
trede vraagt. Anders bouw je een onoplosbare trede en merk je dat pas na een
trainingsrun.

**Stappen**
- [ ] **Eerst meten, dan bouwen.** `random_actions` het masker laten
      respecteren en de floor over de hele ladder opnieuw draaien. Half uur
      werk, en het geeft harde cijfers: hoeveel gaat de floor per trede
      omhoog, en komt er iets van de vier nul-tredes los
- [ ] Palet per trede in `tasks.py`, afgeleid uit `weglaten`
- [ ] Masker in `env.py` (`actie_masker()`), toegepast in `ppo.py` vóór de
      `Categorical`, en in `RandomAgent`
- [ ] Test: palet bevat alles wat de trede vraagt
- [ ] Test: een gemaskeerde actie wordt nooit gekozen
- [ ] F13 opnieuw meten en vastleggen

---

## 🚨 PRIORITEIT 0b — morgen (sessie 6)

Vier thema's, door Koen benoemd aan het eind van sessie 5. **A en B maken
het werk sneller en zichtbaar, C en D zijn het eigenlijke doel** — pas als de
tredes kloppen, mag er een geheugen op gebouwd worden.

| | Thema | Waarom eerst |
|---|---|---|
| **A** | Parallelisme aanzetten | 19 van 20 cores staan stil (F14); alles erna gaat ~10× sneller |
| **B** | Grafisch tonen waar we mee bezig zijn | nu is de stand alleen uit tabellen af te lezen |
| **C** | De 13 tredes op realisme controleren | ze zijn gebouwd vóór de goedkeuring — dat moet eerst recht |
| **D** | Geheugen opbouwen met de B-testen | warm start + trainen; dit is het einddoel van fase 1–2 |

### A — Parallelisme ✅ 2026-08-07
- [x] **Tredes in aparte processen.** `baselines.py --jobs`. Gemeten op de
      laptop: 501,9 s serieel → 87,3 s op 12 processen (**5,8×**). Niet 12×
      omdat de wandtijd nu bepaald wordt door de traagste trede alleen
- [x] Daarbij een stille fout gevonden: alle tredes deelden één random-stroom,
      dus het resultaat hing af van de meetvolgorde. Nu een eigen stroom per
      trede, vastgepind op zijn positie in de ladder — serieel en parallel
      geven identieke cijfers
- [ ] **Niet** `n_envs` verhogen om cores te vullen: F2 en F14 laten zien dat
      de doorvoer vlak is en n=4096 zelfs trager is per tick dan n=512
- [ ] Daarna pas overwegen: `settle_ticks` 600→100 (F7: 3,4×, maar de
      reward-schaal verandert, dus het is een experiment)

### B — Grafisch tonen
- [ ] **Overzichtspagina met de evolutie per trede.** Nu toont
      `experiments/traces/index.html` alleen wat een trede *vraagt*; er moet
      per trede een regel bij met het *resultaat*: vloer, plafond, behaald
      `frac_nonzero`, met of zonder warm start
- [ ] Voeden uit één `experiments/results.csv` die **wél gecommit** wordt —
      lost meteen Q12 op (`experiments/runs/` synct niet en is gitignored,
      dus op de laptop is nu niets van een run terug te zien)
- [ ] Doel is de **evolutie** zien: loopt de ladder op of zakt hij ergens in
- [ ] Leercurves per trede naast elkaar, niet één plot per run

### C — Kloppen de tredes?
- [ ] **B.003 t/m B.013 nakijken** via `experiments/traces/index.html`. Ze
      zijn gebouwd en gemeten vóórdat Koen ze kon beoordelen — de omgekeerde
      volgorde van de afspraak in `docs/CURRICULUM.md`. Niets getraind, dus
      niets verloren, maar de goedkeuring staat open
- [ ] Per trede: houden, aanpassen of schrappen. Nummers liggen pas vast als
      er een meting aan hangt, dus alleen B.001 en B.002 staan vast
- [ ] **Zijn de gemeten cijfers realistisch?** Nalopen of F13 klopt met wat
      je zou verwachten. Concreet te verklaren: waarom scoort een langere
      keten 25,4 erts waar de korte 26,0 haalt (transittijd?), en waarom
      levert B.005 met 24 beurten 49,3 op — is dat alleen de langere episode
      of gebeurt er meer?
- [ ] **Q10 — entiteiten krijgen echte groottes.** Uit thema C gekomen: de
      viewer met sprites maakte zichtbaar dat een mining drill als één vakje
      getekend wordt terwijl hij er negen beslaat. Spec ligt klaar in
      [`docs/SPEC-MULTITILE.md`](../docs/SPEC-MULTITILE.md), genummerd S1–S45.
      **Wacht op goedkeuring van Koen**; S43/S44/S45 zijn open keuzes.
      Nu doen omdat er nog niets getraind is op v2 — later is het duurder
- [ ] Openstaande vragen van Koen: voegt B.010/B.011 (kist) iets toe boven
      B.008/B.009? Moet de plaatketen (furnace) er nu al bij?

### D — Geheugen opbouwen
- [x] **Warm start** — `--init <pad>` in `train.py`, `init_state` in
      `ppo.train()`, `laad_warm_start()` met een leesbare fout bij een
      vormverschil. De optimizer begint bewust schoon: Adam's momenten horen
      bij de vorige taak
- [x] Test: een geladen policy geeft **identieke logits** als de opgeslagen
      policy. 6 tests, gedraaid en groen (torch staat nu ook in `.venv-werk`)
- [ ] Alle 13 tredes delen dezelfde netwerkvorm (2162 acties, 18 kanalen),
      dus dit is één `load_state_dict` — geen migratie zoals v1→v2
- [ ] **Eerste training: B.002.** Die bepaalt of B.001's resultaat betekenis
      had — leert het model zoeken in plaats van onthouden?
- [ ] **Daarna B.003 in twee varianten** (vanaf B.002 én from scratch) =
      `E.002`, het transfer-experiment. Dat is SC2 en het is nooit gemeten
- [ ] Zonder werkende transfer zijn B.004, B.005, B.012 en B.013
      onbereikbaar: daar is de random vloer exact nul (F13)
- [ ] ~100k env-steps lijkt genoeg voor de één-zet-tredes in plaats van 500k
      (F14, één seed — toetsen)

### Afgerond op 2026-08-07
- [x] **Q12 opgelost** — administratie en gewichten staan nu apart.
      `experiments/runs/` (klein, gecommit, reist mee) versus
      `%LOCALAPPDATA%/factosim/checkpoints/` (groot, lokaal). Een
      `checkpoint.txt` in de runmap wijst naar de gewichten
- [x] **Timestamp in de runmapnaam** (`2026-08-07-1432-B.001`), plus:
      `train.py` weigert te schrijven in een bestaande niet-lege runmap
- [x] **E-lijn vastgelegd** in `docs/CURRICULUM.md` §Naamgeving, met de
      werkregel van Koen: **B schrijft geheugen, E leest alleen.** E.001 is
      met terugwerkende kracht de Q9-meting (`q9_gap.py`, uitkomst F11)
- [x] **S44** — uitvoertegel als 19e observatiekanaal. De agent hoeft anker +
      richting + grootte + de zijde-middenformule niet zelf af te leiden
- [x] **torch in `.venv-werk`** (2.13.0+cpu, native ARM64), zodat de
      trainingscode ook op de laptop te draaien is

### E — Kleine opruiming, kan tussendoor
- [ ] **E-lijn invoeren**: `E.001` = de Q9-meting (`scripts/q9_gap.py`),
      `E.002` = het transfer-experiment. Conventie naast de B-lijn in
      `docs/CURRICULUM.md`
- [ ] **Map per trede**: `experiments/traces/` heeft nu 13 × 3 × 2 = 78
      bestanden in één map. Voorstel `experiments/traces/B.003/seed0.html`;
      zelfde vraag voor `experiments/runs/`

---

## 🚨 PRIORITEIT 1 — herstellen wat de nakijkronde brak

De sim en de env zijn geijkt tegen Factorio 1.1 (F9, DEC-12/13/14). Alles
hieronder volgt daaruit en moet vóór fase 2 af zijn — anders vergelijk je
fase 2 met een baseline uit een andere wereld.

### De v2-migratie afmaken — op de trainings-PC
- [x] **Migratie gedraaid en geverifieerd** (2026-08-06, trainings-PC). Alle
      drie de seeds omgezet naar `checkpoint-v2.pt`; `frac_nonzero` blijft
      1,0000 (greedy én sampled) en de tweede-drill-strategie van F5.2
      overleeft (44 erts tegen 26 scripted). De gewichtsomzetting klopt dus,
      niet alleen de actie-afbeelding.
      **Kanttekening:** dit is code-correctheid, geen resultaat. De
      gemigreerde checkpoints zijn wegwerp zodra Q10 (entiteitsgroottes) of
      variatie in t1 doorgaat — dan verandert de wereld en helpt geen
      omzetting meer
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
- [x] **Q9 beantwoord — het is een coördinaat, geen concept** (F11).
      `python scripts/q9_gap.py`: gat elders → 0,0000 op alle drie de seeds,
      onder de random vloer, terwijl scripted overal 1,000 haalt. De policy
      legt zijn belt op (7,5) waar al een belt staat
- [ ] **Volgt uit Q9: krijgt t1 variatie?** Het gat elke episode op een
      willekeurige x maakt van t1 zoeken in plaats van onthouden. `t1_gap`
      heeft de `gap`-parameter al (default 5). Argumenten voor en tegen
      staan bij Q9 in `decisions.md`. Beslissen in dezelfde ronde als Q10 en
      `settle_ticks`, zodat er één keer hertraind wordt in plaats van drie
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

Zie **§PRIORITEIT 0** bovenaan — dat is de lijst voor morgen (A parallelisme,
B grafisch, C tredes controleren, D geheugen opbouwen). Hieronder wat daarna
weer relevant wordt:

1. §9 van `SPELREGELS.md` afmaken — V1–V10 wachten op je oordeel; die
   bepalen de volgorde van fase 3 en 4
2. `settle_ticks`-experiment 600 vs 100 (F7: 3,4× sneller, reward-schaal
   verandert wel — dus een experiment, geen instelling)
3. Q10 (entiteitsgroottes) — hoort bij een ronde waarin de tredes tóch
   wijzigen, want elke wijziging maakt hertrainen nodig
4. Gefactoriseerde actie-head — nodig voor grid-variatie, en het brengt een
   checkpoint van 76 MB terug naar iets hanteerbaars (19,9M van de
   parameters zit in die ene `Linear`)

**Afgerond 2026-08-06 (sessie 5):** migratie geverifieerd, Q9 beantwoord
(F11), curriculum herbouwd als B-ladder (DEC-15), 13 tredes gebouwd en
gemeten (F13), runtimes in kaart (F14).

---

**Conventies:** 🚨 kritiek · 🔄 bezig · ✅ afgerond · ⏳ gepland · 💡 idee.
Geen tijdsinschattingen tenzij expliciet gevraagd.
