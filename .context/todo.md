# TODO — Factorio.AI

**Laatste update:** 2026-08-12 (sessie 12)
**Status:** 🔀 **Koerswijziging.** De tegel-voor-tegel RL-lijn gaat niet
verder: elke trede vroeg een kanaal of een hyperparameter van ons (F37, F41,
F53, F55), en `ScriptedAgent` verslaat de policy op elke task (I.002: 1,0000
tegen 0,1709). Het ontwerp dat ervoor in de plaats komt staat in
[`docs/architect/ARCHITECT.md`](../docs/architect/ARCHITECT.md): architect (demand-pull over de
receptenboom) → blok-catalogus (vast blueprint-boek) → builder. Gebaseerd op
de opzet die Koen in het echte spel heeft laten werken.
**Volgende:** Koens oordeel op **Q21 — belts of requests als transport**
(`ARCHITECT.md` §10). Die vraag bepaalt de rest: bij requests verdampt het
routing-probleem en blijft er vrijwel geen lerende component over, en dan
verandert het einddoel van het project (Q16).

> ⚠️ **`.venv` is stuk** — `No Python at '...\Python312\python.exe'`. De
> CUDA-omgeving start niet, dus trainen kan niet. `.venv-werk` (cpu) werkt
> wel; daar draait de demo op (24 platen, F1).

---

## 🔀 OPEN — na sessie 12 (de nieuwe lijn)

### Direct
- [ ] **Q16–Q21 beantwoorden** (`ARCHITECT.md` §10, koppen in
      `decisions.md`). Begin bij Q21 (transport) en Q16 (algoritme of policy);
      die twee bepalen samen of dit nog een RL-project is
- [ ] **Daarna pas** een DEC voor de koerswijziging + `CLAUDE.md` herschrijven.
      Daar staat nu nog "een neuraal netwerk dat Factorio uitspeelt" en dat
      sluit niet meer aan
- [ ] **De eerste toets** (`ARCHITECT.md` §8): demand-pull-lus met drie
      handgemaakte blokken, doel GEAR, spiraalplaatsing. Geen GPU, groen of
      rood. Toetst poortcontract + volgorde + plaatsing in één keer
- [ ] **`.venv` herstellen** — alleen nodig als er nog getraind gaat worden

### Weten voor je verder gaat
- **De agent was blind door onze eigen keuze.** De conv-head ziet 7×7
  (bereik 3); de Linear-kop die hij verving zag het hele bord.
  `--head-dilations` lost het op en staat sinds F43 op default uit. Wie een
  oud resultaat erbij haalt: dat is met bereik 3 gemeten
- **F44 zegt dat het netwerk het kán**: gedragskloning van `ScriptedAgent`
  gaf 100 % accuracy op precies de afstanden waar PPO nul scoorde. Het
  probleem was exploratie, niet capaciteit
- **De I-ladder is niet af, hij is stilgelegd.** I.003 (`--head-dilations
  4 4`), I.002 doortrekken en I.001 koud staan hieronder en blijven geldige
  metingen — ze zijn alleen niet meer de hoofdlijn

---

**Einddoel:** raketlancering in Factorio 1.1 (DEC-06, DEC-07) — **de weg
ernaartoe staat ter discussie, zie Q16**

Fasering en het waarom van de volgorde: [`docs/ROADMAP.md`](../docs/ROADMAP.md).
Cijfers en baselines: [`docs/FINDINGS.md`](../docs/FINDINGS.md).
Het nieuwe ontwerp: [`docs/architect/ARCHITECT.md`](../docs/architect/ARCHITECT.md).

---

## ⏸️ STILGELEGD — de RL-ladder (was: open na sessie 11)

### Direct
- [ ] **I.003 met `--head-dilations 4 4`, 500k, seed 1, warm** vanaf
      `2026-08-11-1317-H6-warm-richting`. Eén variabele tegen de bestaande
      0,391 (F55). Bereik gaat van 3 naar 11, dus de kist ligt altijd binnen
      zicht. Richting 0,9 → het receptieve veld was de volledige verklaring en
      de pijlen zijn een goedkope vervanging voor bereik. Blijft hij op ~0,4 →
      er speelt iets anders, en dan zou een afstandsveld óók falen
- [ ] **I.002 doortrekken** vanaf `2026-08-11-1505-I002-warm` (greedy 0,1709,
      vloer 0,0010). De afgebroken map `-1520-I002-warm-2M` heeft alleen een
      `metrics.csv`, geen config en geen checkpoint — opnieuw beginnen of
      weggooien. Let op: `--anneal-over` expliciet meegeven bij het verlengen
- [ ] **I.001 koud, 3M** — het eerste voorbehoud van F54. Alle I-resultaten
      zijn warm gestart; wat een koude start doet is niet gemeten

### Als er een dag zonder GPU is
- [ ] **De planner-toets op de mini-boom** (`docs/architect/PLANNER.md` §8). Kan een
      planner uit "ik wil GEAR" zelf de subdoelen afleiden die nu met de hand
      in `tasks.py` staan? Groen of rood in een pytest, geen trainingsrun
- [ ] **Q13–Q15 uit `docs/architect/PLANNER.md` naar `decisions.md`** overzetten:
      gebiedsindeling, het foutcontract planner↔policy, rate-doel of
      "meer is beter"

### Overgenomen uit sessie 10 (nog open)
- [ ] **De twaalf patronen visueel nakijken** (Koen, 2026-08-09):
      `experiments/traces/h001-patronen-koud.html` en `-warm.html`
- [ ] **H.001 met seed 0 en 2**, koud en warm — F49 blijft gelden, en alle
      I-resultaten staan nog op één seed

## Ouder — na sessie 10

### Direct
- [ ] **De twaalf patronen visueel nakijken** (Koen, 2026-08-09). Klaar om te
      openen: `experiments/traces/h001-patronen-koud.html` en
      `-warm.html` — links de scripted oplossing, rechts wat de policy bouwt
      op dezelfde wereld, met de doelcellen geel. Voor elk gemist patroon is
      een **mislukte** wereld gekozen, niet een geslaagde. Gemaakt met
      `scripts/h001_naast_elkaar.py`
- [ ] **Is de noordbocht wel even bereikbaar?** De task is oplosbaar — scripted
      haalt 100 % en 29 erts op alle twaalf, ook mét `dyn+frontier+instroom`.
      Maar dat zegt niets over hoe smal het pad ernaartoe is. Meet de **random
      vloer per patroon**: ligt die voor noordbochten lager dan voor de rest,
      dan is het een bereikbaarheidsprobleem en geen leerprobleem
- [ ] **H.001 met seed 0 en 2**, koud en warm. Warm via `--init` naar het
      `.pt`-bestand (niet de runmap), anders zoekt hij `seed0/checkpoint.pt`
      en faalt — alle seeds horen dezelfde G.003-gewichten te krijgen
- [ ] **Vooraf vastgelegde voorspelling** (2026-08-09): missen seed 0 en 2
      óók de bochten naar het NOORDEN, dan is het structureel en is de as niet
      "vier richtingen × drie offsets" maar "vier absolute bochtrichtingen".
      Missen zij andere patronen, dan is het seed-ruis en klopt die lezing niet
- [ ] H-LADDER.md §6.3 bijstellen: "koud eerst, dan warm, dan beslissen" werkt
      niet — op 1M leek warm een last, op 2M niet meer. Beide moeten tot
      stagnatie vóór je vergelijkt
- [ ] `--resume` en "warm vs koud" lopen door elkaar: elke resume zet de lr
      opnieuw aan, dus 6M in één keer ≠ 1M + 3M + 2M. Route staat per run
      genoteerd, maar één controle-run zou het scheiden

### Daarna
- [ ] H.002 (offset −2 … +2), H.003 (haaks), H.004 (180°, om de drill heen).
      Budget uit de **werkelijke ketenlengte**, niet uit de hoek — bij 180° is
      de route veel langer dan de straal
- [ ] **Critic bordonafhankelijk maken**: `nn.Linear(c2·h·w, 1)` wordt global
      average pooling + `nn.Linear(c2, 1)`. Zonder dat past geen checkpoint op
      een groter bord (DEC-25, H-LADDER.md §6.4)
- [ ] G.004 (afstand 8) als formele SC2-poging. Vraagt een vloermeting met
      ~60 episodes in plaats van 6: "exact nul" is niet aantoonbaar, alleen
      "p < 1e-4"

### Losse eindjes
- [ ] `scripts/q9_gap.py` (E.001) is stuk — zoekt `checkpoint-v2.pt`
- [ ] `docs/SPELREGELS.md` loopt achter op multi-tile (R0, R6, R8, R33, R34)
- [ ] `torch.use_deterministic_algorithms(True)` + de snelheidsprijs meten (F26)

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
      episode-einde, alle 4 tasks stapbaar, t1 aantoonbaar oplosbaar
- [x] `python -m pytest` groen, opgenomen in `/bench`

---

## ✅ PRIORITEIT 0 — het palette (voorstel van Koen, gebouwd 2026-08-07)

**Afgerond.** Gemeten in [F18](../docs/FINDINGS.md), vastgelegd als
[DEC-16](decisions.md), beschreven in
[`CURRICULUM.md`](../docs/CURRICULUM.md) §Het palette. De uitkomst in één
regel: **de negen één-zet-tasks krijgen een 1,9× tot 14,7× hogere vloer, de
vier nul-tasks bewegen niet.** Warm start blijft daar de enige route.

Wat er nog uit volgt staat onder §PRIORITEIT 1 hieronder.

### Het palette: geef de agent per task alleen de stukken die hij nodig heeft

**Het idee.** B.001 geeft alleen belts. De agent kán dan geen inserter
plaatsen, en moet de opzet dus met belts laten werken. Latere tasks geven
belt én inserter en laten hem zelf kiezen.

**De aanleiding is gemeten, niet bedacht.** De smoke run van 2026-08-07 loste
B.001 op met een **inserter** op (7,5) in plaats van een belt: die pakt van
de belt ervoor en zet neer op de belt erna, en overbrugt zo het gat. Werkt
prima -- 27 erts tegen 26 van de scripted agent -- maar het betekent dat
B.001 niet leert wat we dachten dat hij leerde.

**Mechaniek: action masking, geen kleinere actieruimte.** De policy houdt
zijn 2162 logits; wat niet in het palette zit gaat op `-inf` vóór het sampelen.
Zo blijft de netwerkvorm gelijk over alle tasks en blijft warm start werken.
Een andere actieruimte per task zou elke overgang een migratie maken.

**Wat het oplevert** (B.001 met palette `{belt}`):

| | Nu | Met palette |
|---|---|---|
| Acties per beurt | 2162 | **578** |
| Kans de juiste te raken | 1 op 2161 | **1 op 577** |

3,7x kleiner, en dat werkt direct door in de random floor -- de grootheid die
volgens F13 bepaalt of een task leerbaar is.

**Wat het NIET oplevert.** De meerzet-tasks worden er niet door gered:
B.004 vraagt ~6 juiste zetten, en 578 in plaats van 2162 maakt die kans nog
steeds astronomisch klein. B.004, B.005, B.012 en B.013 blijven warm start
nodig hebben.

**Wat het kost.**
- Alle floors opnieuw meten; `RandomAgent` moet het masker ook respecteren,
  anders vergelijk je met een andere vloer
- Je verliest een ontdekkingskanaal: die inserter-brug is geldig Factorio en
  creatiever dan het script. Vroeg sturen, later loslaten -- dat is de ruil
  die Koen voorstelt en die lijkt juist, maar het is een ruil

**Voorgestelde opzet:** het palette volgt uit de task zelf -- wat de task
weglaat, mag de agent plaatsen. B.001 laat een belt weg -> `{belt}`. B.012
laat belt en inserter weg -> `{belt, inserter}`. Verbreden wordt dan een
expliciete keuze en daarmee een echte as van moeilijkheid.

**Invariant die erbij hoort, als test:** het palette moet alles bevatten wat de
task vraagt. Anders bouw je een onoplosbare task en merk je dat pas na een
trainingsrun.

**Stappen**
- [x] **Eerst meten, dan bouwen.** `random_actions` respecteert het masker;
      de hele ladder opnieuw gemeten met én zonder palette uit dezelfde
      random-stroom (`baselines.py --palette both`) → F18
- [x] Palette per task in `tasks.py`, afgeleid uit `weglaten` en `extra`
- [x] Masker in `env.py` (`action_mask()`), toegepast in `ppo.py` vóór de
      `Categorical`, in `evaluate()`, in `trace_episode.py` en in
      `random_actions()`
- [x] Test: palette bevat alles wat de task vraagt (scripted agent mag geen
      enkele geweigerde actie kiezen — over alle 13 tasks)
- [x] Test: een gemaskeerde actie wordt nooit gekozen, en de entropie wordt
      geen NaN (`finfo.min`, niet `-inf`)
- [x] F13/F15 opnieuw gemeten en vastgelegd als F18
- [x] Het palette gaat mee in `config.json` van een run

**Wat het opleverde, tegen de verwachting:**

| | Verwacht in dit voorstel | Gemeten (F18) |
|---|---|---|
| B.001 actieruimte | 2162 → 578 | klopt |
| B.001 vloer | ~3,7× hoger | **1,9×** — de inserter-brug scoorde mee in de oude vloer |
| Nul-tasks | blijven nul | **klopt**: B.004/B.005 exact nul, B.012/B.013 ruis |
| Grootste winst | niet voorspeld | **B.010/B.011, ~14×** — een kist is ongericht, dus 144 i.p.v. 576 acties |

---

## 🚨 PRIORITEIT 0 — B.003/B.005 leren niet, en we weten waaróp niet

**Wat hij leert is een grove heuristiek die de zoekruimte 20× verkleint.**
Op elk bordformaat exact ~20× de vloer (F33). Geen memoriseergrens, geen
zichtprobleem, geen budgetprobleem.

Vijf verklaringen getoetst en verworpen: meer budget (logaritmisch, +0,058
per verdubbeling) · warm start (koud even goed) · bordgrootte · curriculum-
vooroordeel · dichter signaal bij 0,05.

**De kern (F34):** B.001–B.003 zijn *intrinsiek binair*. Eén tegel ernaast is
even waardeloos als de verste hoek. Geen reward-vorm maakt daar een helling
van, want er is geen tussentoestand.

- [ ] **Loopt:** B.005 met `--transport-bonus 0.4`. Lezen op **entropie**:
      zakt hij naar 2–3 dan is er een gradiënt; blijft hij boven 5 dan lag het
      niet aan de schaal. Vergelijkingspunt zonder bonus: 0,0625 / 0,0742 /
      0,0508, entropie ~5,2 van maximaal 6,36
- [ ] **Het echte gat:** bij random komt in **88 %** van de werelden geen
      enkele tegel vooruit. Een hogere bonus verandert niets aan de kans dat
      de eerste goede zet gezet wordt
- [ ] **Kandidaat 1 — aansluiting belonen** in plaats van transport. Een belt
      die grenst aan de keten en de goede kant op wijst geeft signaal bij de
      **eerste** zet; transport doet dat per definitie niet (een item dat
      nergens heen kan beweegt niet)
- [ ] **Kandidaat 2 — leren van de scripted agent** (nabootsen, dan PPO
      verfijnen). Standaardaanpak bij een beloning die onbereikbaar is tot je
      hem toevallig raakt. We hebben een perfecte oplosser die we alleen als
      meetlat gebruiken

## 🚨 PRIORITEIT 1 — twee dingen vóór de volgende trede

- [ ] **`torch.use_deterministic_algorithms(True)`** + `cudnn.benchmark=False`
      + `CUBLAS_WORKSPACE_CONFIG`, en meten wat het aan snelheid kost — één
      run van 50k met en zonder volstaat.
      **Dit wordt urgenter bij B.003, niet minder.** Op B.002 kon "0,716 vs
      0,785" weggezet worden als één gatpositie, want die metriek kent zes
      waarden. B.003 heeft 10 603 werelden, dus daar is `frac_nonzero` een
      echte continue fractie en heeft GPU-ruis vrij spel (F26, F29)
- [x] **`--resume`** — een verkennende run van 10k is geen weggegooid werk
      meer: gewichten, optimizer-state en step-teller reizen mee, en de
      lr-annealing loopt door. `--total-steps` is dan het totaal
- [ ] **Beslissen over de klaar-bonus.** Het bewijs ligt er: kost geen
      eindkwaliteit (14/15 posities met én zonder, F30), levert een gedrag op
      dat perfect met succes correleert (F28), en `klaar_beurt` staat op het
      theoretisch minimum. Aannemen betekent een DEC + `klaar_bonus=3.0` als
      default in `env.py` — en dan zijn alle metingen van vóór die DEC
      gemeten op een andere reward
- [ ] **Runs bewaren, niet weggooien.** Alle runs van 2026-08-07 zijn
      verwijderd toen we opnieuw begonnen; de cijfers staan in FINDINGS maar
      de checkpoints en curves niet. Overweeg een bewaarregel

### De ladder trainen

**De werkwijze staat vast (DEC-18): één doorlopende ketting, elke task warm
gestart vanaf de vorige. Geen koude controlegroepen meer.**

```powershell
python scripts/train.py --task B.001 --seeds 0 1 2 --total-steps 200000
python scripts/train.py --task B.002 --seeds 0 1 2 --total-steps 300000 --init experiments/runs/<B.001-runmap>
```

De ladder telt tien tasks (DEC-19): B.001 → B.002 → B.003 → B.005 → B.007 →
B.008 → B.009 → B.011 → B.012 → B.013.

- [x] **B.001, 3 seeds** — ✅ `frac_nonzero` **1,000 ± 0,000** tegen een vloer
      van 1,03 % (F19). SC1 staat weer, nu op v3 mét palette.
      Runmap `2026-08-07-B.001-v3-palette`
- [x] **B.002, warm vanaf B.001** — ❌ **0,670 ± 0,092**, hypothese (≥0,95)
      verworpen. De warm start draagt over (start op 0,17–0,21), maar de
      policy leert **antwoorden per positie**, geen zoekgedrag: 3, 3 en 4 van
      de 5 gatposities, en 0,000 op de rest (F22)

- [x] **B.002 met 1M steps** — ✅ **0,930 ± 0,091**; seeds 0 en 1 kennen alle
      vijf posities, seed 2 mist er één (F24). Het lag aan het budget, niet
      aan de architectuur: mijn F22-conclusie was voorbarig

### 🚨 Runs zijn niet reproduceerbaar (F26) — dit raakt elke vergelijking

Twee runs met **identieke** task, seed, budget, warm start én reward gaven
`frac_nonzero` 0,9883 en 0,6230. Torch is op CUDA standaard niet-deterministisch;
die verschillen stapelen zich over honderden iteraties op tot een ander leerpad.

- [ ] `torch.use_deterministic_algorithms(True)` + `CUBLAS_WORKSPACE_CONFIG`
      in `train.py`, en **meten wat het aan snelheid kost**
- [ ] Zolang dat er niet is: geen conclusie trekken uit een verschil dat
      kleiner is dan de spreiding tussen runs. Metingen met een groot binair
      effect (`klaar_rate` 0 → niet-0) blijven wél bruikbaar
- [ ] Overweeg meer dan 3 seeds zodra een vergelijking subtiel wordt

### Wat F24 verandert voor elke volgende run

- **300k is te krap** voor een task met variatie. F14's "~100k is genoeg"
  gold voor B.001 met één wereld en generaliseert niet
- **`anneal_lr` schaalt op `total_steps`**, dus een te krap budget is niet
  alleen te weinig tijd maar ook een te snel uitdovende learning rate. De
  policy zat rond 150k in een lokaal optimum (entropie 0,75, `illegal_rate`
  0,85) en klom er daarna uit
- **`illegal_rate` is opgelost**: 0,036 aan het eind. Dat sluit F10, F17.3 en
  F18.1 af — het was geen te lage boete maar te weinig budget
- Een **gefactoriseerde of convolutionele head** blijft aantrekkelijk, maar
  als efficiëntiewinst en niet als voorwaarde. Pas overwegen als een task op
  budget vastloopt

- [ ] **B.003, warm vanaf B.002 (1M-run), minstens 1M steps** — 10 603
      werelden, dus hier kan geen tabel meer in. Dít is de test op zoekgedrag.
      Eerst Koens oordeel over de task (thema C)
- [ ] **B.014** staat klaar en is zelfstandig leerbaar (vloer 0,835 %, F23).
      Kan onafhankelijk van de ladder — de uitkomst is drie getallen, te meten
      met `scripts/b014_per_soort.py`
- [ ] **B.013 is het doelwit van SC2**: vloer nul én 10 603 werelden, dus
      aankomen bewijst transfer. Niet B.004 — die heeft één wereld (F20)
- [ ] `illegal_rate` blijft 0,34–0,43: de policy herhaalt zijn zet in plaats
      van `klaar` te zeggen. Het palette doet daar niets aan (F18.1). Dat is
      een reward-experiment (E.xxx), geen actieruimte-vraag
- [ ] Openstaand uit F18: de ongemaskeerde vloer van B.001 uitsplitsen naar
      het type dat scoorde — dat toetst de hypothese waarom de winst 1,9×
      is en geen 3,7×

### Weten voor je verder gaat

- **Oude checkpoints zijn zonder masker getraind.** F5, F11 en F17 zijn geen
  directe vergelijking meer met wat er nu uit komt. Ze evalueren mét masker is
  een andere meting — geen bug, wel iets om te noemen als je ze erbij haalt
- **Het SC1-resultaat van B.001** (1,000 over 3 seeds) staat op v2: 1×1-
  entiteiten, geen palette. Het telt niet als vergelijkingspunt tot het
  opnieuw gemeten is
- **B.008 ging van 0,52 % naar 0,73 % naar 1,96 %** en dat is nooit verklaard
  (F15). Vermoeden: een 3×3-drill heeft 12 legale ankerposities op het 2×2-
  veld en meer daarvan leveren toevallig een werkende uitvoertegel op.
  Uitzoeken vóór dit als baseline gebruikt wordt — hoort bij thema C
- **`SPELREGELS.md` loopt achter op de multi-tile-wijziging** (R0, R6, R8,
  R33, R34 beschrijven nog 1×1). Het ontwerp staat wel bij in
  `ARCHITECTURE.md` §2; SPELREGELS is het document dat Koen nakijkt, dus dat
  vergt een nakijkronde, geen sed

---

## 🚨 PRIORITEIT 0b — morgen (sessie 6)

Vier thema's, door Koen benoemd aan het eind van sessie 5. **A en B maken
het werk sneller en zichtbaar, C en D zijn het eigenlijke doel** — pas als de
tasks kloppen, mag er een geheugen op gebouwd worden.

| | Thema | Waarom eerst |
|---|---|---|
| **A** | Parallelisme aanzetten | 19 van 20 cores staan stil (F14); alles erna gaat ~10× sneller |
| **B** | Grafisch tonen waar we mee bezig zijn | nu is de stand alleen uit tabellen af te lezen |
| **C** | De 13 tasks op realisme controleren | ze zijn gebouwd vóór de goedkeuring — dat moet eerst recht |
| **D** | Geheugen opbouwen met de B-testen | warm start + trainen; dit is het einddoel van fase 1–2 |

### A — Parallelisme ✅ 2026-08-07
- [x] **Tasks in aparte processen.** `baselines.py --jobs`. Gemeten op de
      laptop: 501,9 s serieel → 87,3 s op 12 processen (**5,8×**). Niet 12×
      omdat de wandtijd nu bepaald wordt door de traagste task alleen
- [x] Daarbij een stille fout gevonden: alle tasks deelden één random-stroom,
      dus het resultaat hing af van de meetvolgorde. Nu een eigen stroom per
      task, vastgepind op zijn positie in de ladder — serieel en parallel
      geven identieke cijfers
- [ ] **Niet** `n_envs` verhogen om cores te vullen: F2 en F14 laten zien dat
      de doorvoer vlak is en n=4096 zelfs trager is per tick dan n=512
- [ ] Daarna pas overwegen: `settle_ticks` 600→100 (F7: 3,4×, maar de
      reward-schaal verandert, dus het is een experiment)

### B — Grafisch tonen
- [ ] **Overzichtspagina met de evolutie per task.** Nu toont
      `experiments/traces/index.html` alleen wat een task *vraagt*; er moet
      per task een regel bij met het *resultaat*: vloer, plafond, behaald
      `frac_nonzero`, met of zonder warm start
- [ ] Voeden uit één `experiments/results.csv` die **wél gecommit** wordt —
      lost meteen Q12 op (`experiments/runs/` synct niet en is gitignored,
      dus op de laptop is nu niets van een run terug te zien)
- [ ] Doel is de **evolutie** zien: loopt de ladder op of zakt hij ergens in
- [ ] Leercurves per task naast elkaar, niet één plot per run

### C — Kloppen de tasks?
- [ ] **B.003 t/m B.013 nakijken** via `experiments/traces/index.html`. Ze
      zijn gebouwd en gemeten vóórdat Koen ze kon beoordelen — de omgekeerde
      volgorde van de afspraak in `docs/CURRICULUM.md`. Niets getraind, dus
      niets verloren, maar de goedkeuring staat open
- [ ] Per task: houden, aanpassen of schrappen. Nummers liggen pas vast als
      er een meting aan hangt, dus alleen B.001 en B.002 staan vast
- [ ] **Zijn de gemeten cijfers realistisch?** Nalopen of F13 klopt met wat
      je zou verwachten. Concreet te verklaren: waarom scoort een langere
      keten 25,4 erts waar de korte 26,0 haalt (transittijd?), en waarom
      levert B.005 met 24 beurten 49,3 op — is dat alleen de langere episode
      of gebeurt er meer?
- [x] **Q10 — entiteiten krijgen echte groottes.** Gebouwd 2026-08-07,
      vastgelegd als [DEC-17](decisions.md); ontwerp in
      [`docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md) §2
- [ ] Openstaande vragen van Koen: voegt B.010/B.011 (kist) iets toe boven
      B.008/B.009? Moet de plaatketen (furnace) er nu al bij?

### D — Geheugen opbouwen
- [x] **Warm start** — `--init <pad>` in `train.py`, `init_state` in
      `ppo.train()`, `laad_warm_start()` met een leesbare fout bij een
      vormverschil. De optimizer begint bewust schoon: Adam's momenten horen
      bij de vorige task
- [x] Test: een geladen policy geeft **identieke logits** als de opgeslagen
      policy. 6 tests, gedraaid en groen (torch staat nu ook in `.venv-werk`)
- [ ] Alle 13 tasks delen dezelfde netwerkvorm (2162 acties, 18 kanalen),
      dus dit is één `load_state_dict` — geen migratie zoals v1→v2
- [ ] **Eerste training: B.002.** Die bepaalt of B.001's resultaat betekenis
      had — leert het model zoeken in plaats van onthouden?
- [ ] **Daarna B.003 in twee varianten** (vanaf B.002 én from scratch) =
      `E.002`, het transfer-experiment. Dat is SC2 en het is nooit gemeten
- [ ] Zonder werkende transfer zijn B.004, B.005, B.012 en B.013
      onbereikbaar: daar is de random vloer exact nul (F13)
- [ ] ~100k env-steps lijkt genoeg voor de één-zet-tasks in plaats van 500k
      (F14, één seed — toetsen)

### Afgerond op 2026-08-07
- [x] **Q12 opgelost** — administratie en gewichten staan nu apart.
      `experiments/runs/` (klein, gecommit, reist mee via git) versus de
      share `\\192.168.0.175\home\sim_telemetry_data\factosim\checkpoints`
      (groot). Een `checkpoint.txt` in de runmap wijst naar de gewichten.
      Sinds de share kan de ene machine warm starten vanaf een checkpoint dat
      de andere getraind heeft; `--ckpt-out` blijft de ontsnapping voor
      buiten het netwerk
- [x] **Timestamp in de runmapnaam** (`2026-08-07-1432-B.001`), plus:
      `train.py` weigert te schrijven in een bestaande niet-lege runmap
- [x] **E-lijn vastgelegd** in `docs/CURRICULUM.md` §Naamgeving, met de
      werkregel van Koen: **B schrijft geheugen, E leest alleen.** E.001 is
      met terugwerkende kracht de Q9-meting (`q9_gap.py`, uitkomst F11)
- [x] **Uitvoertegel als 19e observatiekanaal.** De agent hoeft anker +
      richting + grootte + de zijde-middenformule niet zelf af te leiden
- [x] **torch in `.venv-werk`** (2.13.0+cpu, native ARM64), zodat de
      trainingscode ook op de laptop te draaien is

### E — Kleine opruiming, kan tussendoor
- [ ] **E-lijn invoeren**: `E.001` = de Q9-meting (`scripts/q9_gap.py`),
      `E.002` = het transfer-experiment. Conventie naast de B-lijn in
      `docs/CURRICULUM.md`
- [ ] **Map per task**: `experiments/traces/` heeft nu 13 × 3 × 2 = 78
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
      maar de assembler wordt door **geen enkele task** gebruikt (N8) en
      kost wel actieruimte en observatiekanalen. Overwegen om hem te
      schrappen tot er een tandwiel-task is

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
- [x] `scripts/train.py` — CLI: task, seeds, stappen, `--out` (default
      `experiments/runs/`, nu uitgesloten van de OneDrive-sync), `--smoke`
- [x] Rollout-buffer die de batched env direct indexeert (geen VecEnv-wrapper)
- [x] Commit-hash meeschrijven in `config.json` per run
- [x] **Eerste echte run op t1, 3 seeds** — 500k steps, 512 envs.
      frac_nonzero 1,000 ± 0,000, leermoment ~9k steps
- [x] Resultaat in `experiments/2026-08-05-t1_gap/` + `docs/FINDINGS.md` §F5.1–F5.3
- [x] **SC1 gehaald**: 1,000 tegen een random vloer van 0,341 %
- [ ] **Runmap-naam met tijd** — `train.py:142` maakt `<datum>-<task>`, dus
      een tweede run van dezelfde task op dezelfde dag overschrijft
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
B grafisch, C tasks controleren, D geheugen opbouwen). Hieronder wat daarna
weer relevant wordt:

1. §9 van `SPELREGELS.md` afmaken — V1–V10 wachten op je oordeel; die
   bepalen de volgorde van fase 3 en 4
2. `settle_ticks`-experiment 600 vs 100 (F7: 3,4× sneller, reward-schaal
   verandert wel — dus een experiment, geen instelling)
3. Q10 (entiteitsgroottes) — hoort bij een ronde waarin de tasks tóch
   wijzigen, want elke wijziging maakt hertrainen nodig
4. Gefactoriseerde actie-head — nodig voor grid-variatie, en het brengt een
   checkpoint van 76 MB terug naar iets hanteerbaars (19,9M van de
   parameters zit in die ene `Linear`)

**Afgerond 2026-08-06 (sessie 5):** migratie geverifieerd, Q9 beantwoord
(F11), curriculum herbouwd als B-ladder (DEC-15), 13 tasks gebouwd en
gemeten (F13), runtimes in kaart (F14).

---

**Conventies:** 🚨 kritiek · 🔄 bezig · ✅ afgerond · ⏳ gepland · 💡 idee.
Geen tijdsinschattingen tenzij expliciet gevraagd.
