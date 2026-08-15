# Beslissingen & open vragen

Nieuwe entries bovenaan. Elke beslissing krijgt een ID (DEC-xx) zodat
andere documenten ernaar kunnen verwijzen zonder te kopiëren.

---

## OPEN VRAGEN

### Q16–Q21 · 2026-08-12 · De koerswijziging naar blokken — zes vragen
Volledig uitgeschreven in [`docs/architect/ARCHITECT.md`](../docs/architect/ARCHITECT.md) §10.
Hier alleen de kop, zodat ze vindbaar zijn vanuit dit bestand:

| | vraag | waarom het bindt |
|---|---|---|
| **Q16** | Is de builder een algoritme of een policy? | Bij "algoritme" zit er in het hele ontwerp geen neuraal netwerk meer, en verandert het einddoel van het project |
| **Q17** | Alle technologie ontgrendeld tot de raket staat? | Bepaalt of de boom statisch is; met onderzoek erbij is de architect geen eenmalige DAG-oplossing meer |
| **Q18** | Wat is de eenheid van een regio? | Vaste rechthoeken of vrije gebieden — bepaalt de moeilijkheid van de plaatsing |
| **Q19** | Blijft `env.py` bestaan? | Zonder RL-lijn heeft de wrapper geen gebruiker; verwijderen raakt de reproduceerbaarheid van F1–F58 |
| **Q20** | Waar komt de kaart vandaan? | Gegenereerd of uit een echte save; het tweede vraagt de mod-route van fase 5 |
| **Q21** | Belts of requests als transport? | De opzet die in het echte spel wérkte, liet stations hun invoer requesten. Onze sim kent alleen belts — de moeilijkste variant. **Zwaarste vraag van de zes** |

**Nog niets van besloten.** Er staat deze sessie bewust geen DEC tegenover:
het ontwerp ligt er, het oordeel van Koen niet. Q13–Q15 uit
[`docs/architect/PLANNER.md`](../docs/architect/PLANNER.md) zijn nog steeds niet naar dit bestand
overgezet en gaan deels op in het bovenstaande.

### Q12 · 2026-08-06 · De experimentadministratie synct niet mee
`experiments/runs/` is op beide machines uitgesloten van de OneDrive-sync
(DEC-10, `docs/WORKFLOW.md`) én staat in `.gitignore`. Dat was bedoeld om
checkpoints van GB's buiten de cloud te houden, maar het treft de hele map:
`config.json`, `metrics.csv`, `curves.png` en de run-`README.md` — precies
de artefacten die een resultaat reproduceerbaar maken (DEC-09) — bestaan
daardoor maar op één machine en in geen enkele backup.
**Zichtbaar geworden:** het SC1-resultaat van 2026-08-05 staat volledig op
de trainings-PC. Op de laptop is er morgen niets van terug te vinden behalve
wat er in `docs/FINDINGS.md` §F5 is overgeschreven.
**Grootteverhouding:** per run ~1 MB aan administratie tegen ~380 MB aan
checkpoints. De scheiding is scherp genoeg om anders te leggen.
**Voorstel:** `train.py` een aparte `--ckpt-out` geven die default buiten
OneDrive schrijft, en `experiments/runs/` weer laten syncen én committen —
dan reist de administratie mee en blijven alleen de gewichten lokaal.
**Te beslissen:** dat, of de administratie handmatig kopiëren naar een
gesyncte map na elke run.

### ~~Q9~~ · beantwoord 2026-08-06 → zie [F11](../docs/FINDINGS.md)
Heeft de t1-policy *"leg een belt op (7,5)"* geleerd of *"zoek het gat"*?
**Antwoord: de coördinaat.** Met het gat op een andere x scoort hij 0,0000
op alle drie de seeds — onder de random vloer — terwijl scripted overal
1,000 haalt. Hij legt zijn belt op (7,5) waar al een belt staat en kijkt
nooit naar het echte gat. Gemeten met `python scripts/q9_gap.py`.

**Wat er nog wél te beslissen valt (nieuw, uit dit antwoord):** krijgt t1
variatie? Het gat elke episode op een willekeurige x maakt van t1 een task
die zoeken vereist in plaats van onthouden. Argumenten:
- **Voor:** een gememoriseerde coördinaat draagt niet over, en transfer is
  precies wat fase 2 moet aantonen (SC2). Zonder variatie meet fase 2 de
  transfer van een zet, niet van een vaardigheid.
- **Voor:** het is één regel in `tasks.py` — `t1_gap` heeft sinds
  2026-08-06 al een `gap`-parameter (default 5, ongewijzigd).
- **Tegen:** het maakt t1 moeilijker, en t1 is de enige task waar random
  nog signaal geeft (F3). De random vloer per positie is 0,39–1,12 %, dus
  het signaal blijft bestaan — maar of PPO het met variatie nog vindt, is
  niet gemeten.
- **Tegen:** het verandert de task, dus SC1 moet er sowieso opnieuw op
  gemeten worden. Dat moest toch al na de v2-ijking.

Volgorde-argument: dit hoort bij dezelfde ronde t1-wijzigingen als Q10 en
het `settle_ticks`-experiment, zodat er één keer hertraind wordt in plaats
van drie keer.

### ~~Q11~~ · beantwoord 2026-08-06 → zie DEC-12
Visuele verificatie van wat de agent bouwt. Opgelost met een
schaakbordweergave (ASCII + zelfstandige HTML met schuifbalk), gevoed uit
één trace zodat terminal en browser gegarandeerd hetzelfde tonen. Geen
sprites: auteursrechtelijk en op 12×12 minder leesbaar dan gekleurde vlakken
met letters. `scripts/trace_episode.py`.

### Q10 · 2026-08-06 · Wanneer krijgen entiteiten echte groottes?
**Stand van zaken (feit, geen vraag):** in `sim.py` is elke entiteit 1×1 en
voert een drill uit naar de ene tegel in zijn richting. In Factorio 1.1 is
een electric mining drill 3×3 met de output op één tegel aan de rand, een
furnace 2×2 en een assembler 3×3. Bewuste versimpeling, vastgelegd in
[`docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md) §6.
**Gevolg dat nu al zichtbaar is:** de tweede drill die de policy op (8,2)
zet (F5.2) staat pal naast de drill op (7,1) — met echte 3×3-groottes
overlappen die en is de plaatsing illegaal. De geleerde strategie is dus
niet één-op-één overdraagbaar naar het echte spel.
**Bijgewerkt 2026-08-06 na de nakijkronde** (`docs/SPELREGELS.md` N1, N4,
N7, N10, N15):
- De echte plaatsingsregel is ruimer dan gedacht — een drill mag staan zodra
  er erts in zijn **5×5-mijngebied** ligt, niet in zijn 3×3-footprint. Onze
  regel (drill alleen op erts) is dus **strikter** dan het spel, en dat is de
  veilige kant: alles wat de agent leert is plaatsbaar. Besloten die strenge
  regel te houden (N4).
- Echte groottes lossen F5.2 **niet** op: ook met 3×3-footprints passen er
  2 tot 6 drills rond het ertsveld. De gratis tweede drill is een
  kostenprobleem (V2), geen geometrieprobleem.
- Goed nieuws: één actie plaatst de hele footprint, dus de actieruimte hoeft
  niet te groeien en een 3×3-drill kost één beurt, geen negen (N15).
- Complicatie: de groottes lopen onderling niet gelijk (drill 3×3, furnace
  2×2, assembler 3×3), dus uitlijning wordt zelf onderdeel van het probleem.

**Nog te beslissen:** fase 3 (export mapt) of fase 4 (sim krijgt groottes).
Het argument voor fase 4 én vóór fase 2 is dat transfer een verkeerde les
anders in een policy bakt die we daarna meeslepen. Kosten: multi-tile
entiteiten in `sim.py`, ertsveld naar 3×3, en SC1 opnieuw meten.

---

## BESLISSINGEN

### DEC-26 · 2026-08-09 · Het budgetprotocol rekent in procentpunten, niet in ×vloer

**Beslissing (Koen):** *"ja, klopt, ik zou ook omrekenen naar procentpunten,
dat gaat algemener zijn dan dit."*

Het protocol vergelijkt de laatste twee vensters van 20 % van een run en
besluit daarop of er verlengd wordt. De drempels stonden in **×vloer**, en die
maat is schaalafhankelijk: dezelfde relatieve groei geeft een ander getal
zodra de vloer verandert.

Gemeten op 2026-08-09: **+1,7 procentpunt** groei is `+0,20×` op G.001
(vloer 0,086) en `+0,69×` op G.002 (vloer 0,025) — de eerste zegt "verleng 1M",
de tweede "verleng 3M", bij precies dezelfde vooruitgang.

| winst over het venster | actie |
|---|---|
| > +2,25 pp | +3M steps |
| +0,75 … +2,25 pp | +2M |
| +0,30 … +0,75 pp | +1M |
| < +0,30 pp | stoppen — hij zit vast |

Omgerekend uit de oorspronkelijke drempels bij de C.002-vloer van 0,15, waar
ze op gekalibreerd waren. Let bij het stoppen ook op de entropie: zakt die
onder ~0,1 terwijl de score ver van het plafond ligt, dan is die seed
verloren.

---

### DEC-25 · 2026-08-09 · De conv-head is de standaard, de Linear-kop vervalt

**Aanleiding (Koen):** *"De Linear-head vervalt. Niet omdat hij slecht
presteert — hij haalt 4,80× op C.002 — maar omdat hij kwadratisch schaalt."*

| bord | `Linear(c2·H·W → n_actions)` | `Conv2d(c2 → 15)` |
|---|---|---|
| 12×12 | 19,9M parameters | 8.640 |
| 24×24 | 319M | 8.640 |
| 48×48 | 5,1 miljard | 8.640 |

Een echte Factorio-kaart is duizenden tegels breed, dus dit is geen
optimalisatieprobleem maar een muur.

**Wat de omslag mogelijk maakte:** de conv-kop loopt op C.002 vast op 2,04×
(F47) omdat die task vraagt het héle bord te lezen. Op G.001, waar het doel op
vaste korte afstand ligt, haalt dezelfde kop 100 % (F48). De beperking zat in
de taakopzet, niet in de architectuur — en die niet-lokaliteit is een
eigenschap van ons ontwerp, niet van het spel.

**Openstaand:** de **critic** is nog wel grid-gebonden
(`nn.Linear(c2·h·w, 1)`), dus een checkpoint past nog niet op een groter bord
zonder die laag opnieuw te leren. De fix is dezelfde behandeling als
`actor_speciaal`: global average pooling en `nn.Linear(c2, 1)`. Zie
`docs/H-LADDER.md` §6.4.

---

### DEC-24 · 2026-08-08 · De klaar-bonus normaliseert op wat de task minimaal vraagt

**Beslissing (Koen):** *"ik zou de klaar-factor altijd 3 laten zijn bij het
optimaal aantal zetten. Dus bij B.004 is dat op zet 3 in plaats van bij andere
op zet 2. Te vroeg klaar zeggen is eigenlijk ook fout en zou minder punten
moeten opleveren."*

    was:   klaar_bonus × (build_steps − beurt) / (build_steps − 1)
    nu:    klaar_bonus × (build_steps − beurt) / (build_steps − min_zetten − 1)
           geclipt op [0, 1], en nog steeds alleen als er geproduceerd is

**Waarom de oude formule fout was.** De vroegst mogelijke `klaar` ligt één
beurt ná de laatste nodige zet, en die verschuift met de task:

| zetten | vroegst mogelijk | oude bonus | nu |
|---|---|---|---|
| 1 (B.001–B.003) | beurt 2 | 2,4 | **3,0** |
| 2 (B.004) | beurt 3 | 1,8 | **3,0** |
| 4 | beurt 5 | 0,6 | **3,0** |
| 5 | beurt 6 | **0,0** | **3,0** |

Een task met meer zetten kon dus structureel minder verdienen, en bij vijf
zetten viel de prikkel helemaal weg — precies waar netjes afsluiten het meest
waard is. De prikkel hoort te zijn *"stop zodra je klaar bent"*, niet *"stop
vroeg in absolute zin"*.

**Te vroeg stoppen levert niets op**, en dat is nu dubbel afgedekt: de
voorwaarde `[er is geproduceerd]` vangt de onafgemaakte keten af, en de clip
op 1,0 zorgt dat een halve keten die toevallig tóch iets oplevert er geen
extra bonus voor krijgt. Vastgelegd in
`test_te_vroeg_klaar_levert_niets_op`.

**`min_zetten` komt uit het doelplan**, niet uit een constante: `Task.reset()`
telt hoeveel cellen er nog ontbreken. Een task die verandert houdt zijn bonus
dus vanzelf kloppend.

**Gevolg:** F27 en F30 zijn op de oude formule gemeten. De bonus op B.001 gaat
van 2,4 naar 3,0, dus `mean_reward` daar is niet meer vergelijkbaar —
`frac_nonzero`, `klaar_rate` en `klaar_beurt` wel, want die veranderen niet
van definitie.

### DEC-23 · 2026-08-08 · De furnace is een burner, en brandstof komt uit een bron-kist

**Beslissing (Koen):** de stone furnace verbruikt **coal**. Zonder brandstof
staat hij stil, hoeveel erts er ook in zit. De brandstof komt uit een kist die
**niet leegraakt** (`sim.chest_bron`), met een vaste inserter ertussen — zo is
brandstof een gegeven en geen tweede mijnketen om te bouwen.

**Rationale:**
- Koens formulering: *"laat de coal uit een kist komen die in de furnace laadt
  via een inserter. Dat maakt dat traject korter en zo kunnen er geen fouten
  gebeuren met de brandstoftoevoer."*
- Zonder brandstof was de furnace een gratis machine, en dat is precies het
  soort versimpeling dat later een verkeerd resultaat oplevert (fase 4 van de
  ROADMAP gaat over realisme).
- Drie inserters plaatsen zou de task over de klif van F13 duwen (vloer nul,
  alleen bereikbaar met warm start). Met de coal-inserter voorgebouwd zijn het
  er twee — al krap, maar meetbaar.

**Constanten, uit de wiki en niet geschat** (F32):

| | Factorio | factosim (4× snellere tick) |
|---|---|---|
| iron ore → plate | 3,2 s = 192 ticks | 48 ticks (`furnace_ticks`, ongewijzigd) |
| coal | 4 MJ bij 90 kW = 44,4 s | **667 ticks** (`coal_ticks`) |
| platen per coal | 13,9 | **13** |

**Bewuste versimpeling:** de hele smeltcyclus wordt vooraf van de brandstof
afgeschreven in plaats van tick voor tick. Het verbruik per plaat is identiek
en het scheelt een teller die elke tick over alle N werelden moet lopen.

**Gevolg:**
- `N_ITEM` 4 → 5 en de observatie 19 → 20 kanalen. **Geen hertraining nodig**:
  `migrate.py` zet een nieuw kanaal op nul, zoals bij v1 → v2. Dat was een
  eerdere inschatting van Claude die niet klopte
- **F1 blijft 24 platen** — gemeten, niet aangenomen. De furnace was al de
  bottleneck, dus brandstof verandert de referentie niet
- Elke bestaande furnace-keten moet een coal-bron krijgen: `plaatketen()` en
  `demo.py` zijn aangepast, met `zet_coal_bron()` als expliciete stap. Een
  bron is een eigenschap van de wereld, geen entiteit die je plaatst
- Een gewone kist blijft een eindpunt; alleen een kist met `chest_bron > 0`
  levert iets

### DEC-22 · 2026-08-08 · De ladder groeit taak voor taak, niet vooruit

**Beslissing (Koen):** B.005 t/m B.013 zijn verwijderd, en het oude B.014
(belt-of-inserter) is hernummerd naar **B.004**. De ladder telt nu vier
tasks: B.001, B.002, B.003, B.004. Elke volgende task wordt pas uitgeschreven
op grond van wat de vorige opleverde.

**Rationale:**
- Ze waren gebouwd op 2026-08-06, allemaal tegelijk, vóór er ook maar één
  getraind was. Precies wat `CURRICULUM.md` §"Hoe een task tot stand komt"
  verbiedt — en die afspraak is toen aangescherpt maar het werk bleef staan.
- Wat we sindsdien geleerd hebben, had die tasks hoe dan ook veranderd: het
  palette (DEC-16), de kolomvariatie (DEC-20), de klaar-bonus. Een task die
  ontworpen is vóór drie van die inzichten meet iets anders dan bedoeld.
- Koens formulering: *"ik wil test per test uitschrijven afhankelijk van de
  resultaten die we gekregen hebben uit vorige testen."*

**Waarom de nummers hergebruikt mogen worden.** De afspraak is dat een nummer
vastligt zodra er een **meting** aan hangt. Aan B.004–B.013 hingen alleen
vloermetingen, nooit een trainingsrun. Vanaf de eerste training ligt een
nummer vast, want dan verwijzen runmappen en FINDINGS ernaar.

**Gevolg:**
- `TASKS` en `CURRICULUM` bevatten nog vier tasks; `VAST_EN_VERVALLEN`
  (DEC-19) is overbodig geworden en verdwenen
- **F13, F15, F18 en F21 spreken over tasks die niet meer bestaan**, en
  `B.004` betekent daar iets anders. Er staat een waarschuwing bovenaan
  `FINDINGS.md`; de metingen zelf blijven, want ze onderbouwen DEC-15, DEC-19
  en DEC-20
- De tests die aan B.005/B.008/B.012 hingen toetsten `_task_factory`-mechaniek
  (variabele opzet, alles-weglaten, een tweede type erbij). Die is blijvend
  nodig en wordt nu rechtstreeks getest, los van namen uit de ladder
- `scripts/b014_per_soort.py` → `scripts/b004_per_soort.py`

### DEC-20 · 2026-08-07 · De kolommen variëren mee: 81 → 2 268 opzetten

**Beslissing (Koen):** bij een variabele opzet verspringen niet alleen de
**rijen** van drill en kist, maar ook hun **kolommen**. Het ertsveld kan op
kolom 0–6 staan in plaats van altijd 1, de kist op 5–11 in plaats van altijd
10.

**Rationale:**
- Koen: *"ik denk dat er veel meer variatie in de seeds moet komen, ze zijn
  quasi elke keer hetzelfde."* Gemeten in [F20](../docs/FINDINGS.md) en hij
  had gelijk: de "variabele" tasks hadden **81** werelden, omdat alleen de
  rijen varieerden. Een netwerk met 19,96 M parameters leert die tabel uit
  het hoofd; dan toont een hoge score generalisatie noch zoekgedrag.
- Twee constanten (`KOL_ERTS`, `KOL_KIST`) waren de enige reden dat de ruimte
  zo klein was. De keten hield zijn vorm al — drill → belt → bocht → belt →
  inserter → kist — dus het doelplan blijft eenduidig en `ScriptedAgent`
  hoefde niet te veranderen.

**Uitvoering.** Alle geldige combinaties staan in één tabel (`OPZETTEN`,
opgebouwd door `geldige_opzetten()`), en een task trekt daar uniform uit. Per
as apart trekken zou opzetten opleveren waar de keten niet in past — de kist
links van de drill bijvoorbeeld. `_keten()` bouwt het horizontale stuk nu met
een masker in plaats van `np.tile`, want met variabele kolommen is dat stuk
niet in elke wereld even lang.

**Gemeten effect** ([F21](../docs/FINDINGS.md)):

| Task | Werelden vóór | Werelden na |
|---|---|---|
| B.003, B.013 | 645 | **10 603+** |
| B.005, B.007, B.009, B.011 | 81 | **2 268** |
| B.008 | 9 | **54** |

**Wat níét verandert:** B.001, B.002 en B.012 houden hun vaste opzet — die
staan op een andere as (B.001 is de instap, B.002 varieert de gatpositie).

**Gevolg:**
- De floors van B.003, B.005, B.007, B.008, B.009, B.011 en B.013 uit F18
  vervallen en zijn opnieuw gemeten
- Twee tests in `test_env.py` namen aan dat het erts op kolom 1 ligt; die
  toetsen nu tegen `env.kol_erts`. De wereld is veranderd, niet de
  implementatie stuk

### DEC-19 · 2026-08-07 · Tasks met één wereld horen niet in de ladder

**Beslissing (Koen):** B.004, B.006 en B.010 gaan uit `CURRICULUM`. Ze blijven
in `TASKS` staan, want er hangen metingen aan (F13, F15, F18) die
reproduceerbaar moeten blijven.

**Rationale:**
- Gemeten in [F20](../docs/FINDINGS.md): deze drie hebben **exact één
  wereld**. Alle envs in een batch zijn identiek en een reset levert niets
  nieuws. Koens formulering: *"dat is 3× dezelfde seed, daar leren we niets
  mee."* Drie seeds meten daar alleen de netwerkinitialisatie.
- Een policy kan er per definitie niets anders leren dan één coördinaat —
  dezelfde val als [F11](../docs/FINDINGS.md), een niveau hoger.
- Er verdwijnt geen component uit de ladder: B.004 → B.005 (alle belts),
  B.006 → B.007 (inserter), B.010 → B.011 (chest). De variabele tegenhanger
  test hetzelfde onderdeel en is strikt informatiever.
- **B.001 blijft** met zijn ene wereld. Dat is bewust: het is de enige plek
  waar de random vloer signaal geeft, dus het startpunt van de hele ladder.
  Wat B.001 aantoont is dat de leerlus werkt, niet dat er iets generaliseert.

**Gevolg:**
- Ladder: B.001 → B.002 → B.003 → B.005 → B.007 → B.008 → B.009 → B.011 →
  B.012 → B.013 (tien in plaats van dertien)
- **SC2 gaat naar B.013 of B.005**, niet naar B.004. Die twee hebben vloer nul
  én echte variatie; B.004 zou "de agent kan één layout bouwen" bewijzen
- `seed_streams()` in `baselines.py` pint de random-stroom sinds nu op
  `sorted(TASKS)` in plaats van op `CURRICULUM` — anders had het inkorten van
  de ladder stilletjes elke floor van F18 op een andere stroom gezet

### DEC-18 · 2026-08-07 · Geen koude runs meer na B.001; transfer bewijs je met bereikbaarheid

**Beslissing (Koen):** na B.001 wordt elke task **warm gestart** vanaf de
vorige. We trainen geen from-scratch controlegroep meer naast elke warme run.
**SC2 is daarop herschreven**: transfer is bewezen zodra de warme ketting een
task haalt waar de random vloer exact nul is.

**Rationale:**
- Op B.004, B.005, B.012 en B.013 is de vloer **exact nul** over 20 480
  potjes ([F18](../docs/FINDINGS.md)). Geen reward-variatie betekent geen
  gradient; een koude run daar is geen zwakkere leerling maar een
  wiskundige onmogelijkheid. Een controlegroep die per definitie nul scoort
  meet niets.
- Precies dáár moet transfer werken. De koude vergelijking kan alleen op de
  makkelijke tasks (B.002, B.003), en daar is de uitkomst het minst
  interessant — die zijn zelfstandig leerbaar.
- Aankomen op een nul-vloer-task is een **sterker** bewijs dan een
  snelheidsverschil: het is niet "sneller" maar "anders onmogelijk".
- Het scheelt de helft van de rekentijd, maar dat is de bijvangst, niet de
  reden.

**Wat we ermee opgeven, expliciet:** we kunnen niet meer zeggen *hoeveel*
warm start scheelt op een task die ook koud leerbaar is. Als dat getal ooit
nodig blijkt (bijvoorbeeld om te kiezen tussen twee warm-start-strategieën),
is het één extra run op B.002 — niet een structurele werkwijze.

**Gevolg:**
- SC2 en SC4 in [`CLAUDE.md`](../CLAUDE.md) herschreven
- E.002 zoals oorspronkelijk bedoeld (warm versus cold op B.003) vervalt;
  de E-lijn blijft bestaan voor metingen die geen geheugen schrijven
- De ladder wordt één doorlopende ketting: B.001 → B.002 → B.003 → …, elke
  stap met `--init` naar de runmap van de vorige

### DEC-17 · 2026-08-07 · Entiteiten krijgen hun echte groottes

**Beslissing:** drill 3×3, assembler 3×3, furnace 2×2; belt, inserter en
chest blijven 1×1. Eén actie plaatst de hele footprint, dus de actieruimte
blijft 2162 en een 3×3-drill kost één beurt, geen negen. Het ontwerp
(ankerarray, uitvoertegel, plaatsingsregels) staat in
[`docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md) §2 en §4.

Dit was **Q10**, open sinds sessie 3, zichtbaar geworden toen de viewer
sprites ging tonen: de simulator tekende een drill als één vakje.

**Koens drie keuzes** bij de spec:

1. **Het ertsveld blijft 2×2** — mijn voorstel voor 3×3 is afgewezen. Gemeten
   gevolg: een 3×3-drill houdt daarmee 12 legale ankerposities, ruim genoeg
   voor de variabele tasks
2. **De agent ziet waar het erts eruit komt** — 19e observatiekanaal. Zijn
   redenering: dat hoeft hij niet uit te proberen, dat weet hij. Bewust de
   *uitvoertegel* en niet het *anker*: het anker is af te leiden uit de vorm,
   de uitvoertegel volgt uit een rekensom die we de agent niet willen laten
   ontdekken
3. **Furnace en assembler gaan in dezelfde stap mee** — de ankerconstructie is
   het werk, de groottetabel erbij is één regel

**Rationale om het nú te doen:** er was niets getraind op v2, dus er ging geen
trainingsresultaat verloren. Na de eerste runs was het duurder geweest.

**Gevolg:**
- F1 (23 → 24 platen) en alle vloeren zijn opnieuw gemeten (F15)
- De spec is eerst uitgeschreven en goedgekeurd, daarna pas gebouwd — de
  werkverdeling uit `CURRICULUM.md` die de sessie ervoor geschonden was
- Het losse specdocument is opgeruimd toen het gebouwd was; wat er nog geldt
  staat in `ARCHITECTURE.md`, wat besloten is staat hier

### DEC-16 · 2026-08-07 · Elke task deelt alleen uit wat hij weglaat (het palette)

**Beslissing:** een task geeft de agent uitsluitend de entiteitstypes die
hij zelf uit de keten weglaat. B.001 laat een belt weg → de agent mag alleen
belts plaatsen. Uitgevoerd als **action masking**, niet als een kleinere
actieruimte: de policy houdt zijn 2162 logits, alles buiten het palette gaat op
`finfo.min` vóór het sampelen.

**Rationale:**
- [F17.1](../docs/FINDINGS.md) mat dat de B.001-policy het gat overbrugde met
  een **inserter** in plaats van het te dichten met een belt. Geldig
  Factorio, 27 erts tegen 26 van het script — maar dan meet de task niet wat
  er op het etiket staat, en is de as "component" die DEC-15 introduceerde
  niet echt geïsoleerd.
- Masker en geen kleinere kop, omdat alle tasks dan dezelfde netwerkvorm
  houden. Een eigen actieruimte per task zou van élke overgang in het
  curriculum een migratie maken (vergelijk DEC-13, waar dat één keer nodig
  was en meteen `migrate.py` opleverde).
- Het palette wordt **afgeleid** uit `weglaten`/`extra` in `tasks._step`, niet
  apart ingesteld. Anders kan iemand een task verbreden en het palette
  vergeten — en dan is de task onoplosbaar zonder dat iets dat meldt. Er
  staat een test op (`tests/test_palette.py`).

**Gevolg:**
- **Alle vloeren zijn opnieuw gemeten** ([F18](../docs/FINDINGS.md)): random
  trekt binnen het palette, want een vloer over een grotere ruimte is geen
  vergelijkingspunt voor een gemaskeerde policy. De oude vloeren blijven
  reproduceerbaar met `baselines.py --palette off`.
- **Checkpoints blijven geldig** — de vorm verandert niet. Maar een policy
  die zonder masker getraind is, wordt met masker anders geëvalueerd; F5, F11
  en F17 zijn gemeten zonder en zijn daarmee geen directe vergelijking meer.
- We geven een ontdekkingskanaal op. De inserter-brug was creatiever dan het
  script. Vroeg sturen, later loslaten: het palette verbreden wordt een
  expliciete keuze in `weglaten`, en daarmee een as van moeilijkheid.

### DEC-15 · 2026-08-06 · De basisladder vervangt t1–t4

**Beslissing:** het curriculum wordt opnieuw opgebouwd als een ladder die
**één component per task** isoleert, met vast en variabel als aparte assen.
Tasks heten `B.001`, `B.002`, … — voorloopnullen, geen beschrijving in de
naam. Wat een task doet staat uitsluitend in
[`docs/CURRICULUM.md`](../docs/CURRICULUM.md).

**Rationale:**
- t1–t4 combineerden vanaf de eerste task meerdere componenten. Faalt zo'n
  task, dan is niet toe te wijzen welk onderdeel het deed.
- [F11](../docs/FINDINGS.md) toonde gemeten aan dat een vaste opzet een
  gememoriseerde coördinaat oplevert: met het gat elders scoort de
  SC1-policy 0,0000 op alle drie de seeds, ónder de random vloer. Variatie
  is daarmee een as van het curriculum, geen uitbreiding voor later.
- Koen stuurt op de inhoud van de tasks; hij kent het spel. De
  werkverdeling (hij specificeert → Claude bouwt en meet → hij keurt de
  scripted oplossing visueel → dán pas trainen) staat in `CURRICULUM.md`.

**Gevolg:**
- **DEC-01 vervalt** — niet de redenering erachter (zonder gradient leert
  PPO niets, dat blijft staan en is nu sterker: op de oude t2 scoort random
  0 van 40 960), wel de concrete volgorde t1→t2→t3→t4.
- De metingen aan de oude ladder **blijven** in `FINDINGS.md`. Ze zijn de
  reden voor de herstart; ze weggooien maakt over drie maanden onvindbaar
  waarom deze ladder bestaat.
- De code (`tasks.py` t1–t4, plus wat eraan hangt in `tests/` en `scripts/`)
  wordt in één keer opgeruimd zodra de basisladder er staat. Nu al slopen
  betekent B.001 slopen — dat ís `t1_gap`.
- SC1 t/m SC4 in `CLAUDE.md` verwijzen naar t1–t4 en moeten meeverhuizen.

### DEC-14 · 2026-08-06 · De sim mag strenger zijn dan het spel, nooit ruimer

Bij elke afwijking tussen `factosim` en Factorio 1.1 kiezen we de kant die
**minder** toelaat dan het echte spel.

**Rationale.** Een te strenge sim kost onvolledigheid: de agent ontdekt
bepaalde legale layouts nooit. Een te ruime sim kost geldigheid: hij leert
layouts die in het spel niet bestaan, en dat merk je pas bij de
blueprint-export in fase 3 — het duurste moment om erachter te komen.

**Concreet toegepast** (`docs/SPELREGELS.md` N4, N9):
- Een drill mag bij ons alleen op erts, terwijl het spel al plaatsing
  toestaat zodra er erts in het 5×5-mijngebied ligt.
- Een inserter mag niet uit een drill pakken. Dat wás een bug: het gaf een
  keten van 3 tegels die in Factorio niet bestaat.

**Prijs die we accepteren:** de agent vindt nooit de truc waarbij een drill
half naast het ertsveld hangt en er met zijn mijngebied in reikt. Dat kost
pas iets als we optimale layouts willen — fase 4/5.

---

### DEC-13 · 2026-08-06 · Actie- en observatieformaat v2

Actieruimte van 3457 naar **2162**, observatie van 17 naar **18** kanalen.

**Wat er veranderde:**
- Furnace, assembler en chest krijgen geen richting meer aangeboden. Die doet
  mechanisch niets — niet bij ons en niet in het spel — en maakte 1296 van de
  3456 bouwacties tot exacte duplicaten (N14).
- Een **klaar-actie** erbij. Die beëindigt alleen de bouwfase; de wereld
  loopt de resterende ticks uit. Zou klaar zeggen de episode inkorten, dan
  kost het productie en gebruikt geen agent het (N16).
- Het **beurtnummer** als observatiekanaal. Zonder dat kan de agent vroeg
  gedrag niet van laat onderscheiden — op t4 (24 beurten) is dat het verschil
  tussen bouwen en afmaken.

**Rationale voor nu en niet later:** alle drie raken dezelfde codering en
breken dezelfde checkpoints. Ze samen doen kost één migratie in plaats van
drie. En fase 2 is transfer — wat daar in een policy gebakken wordt, sleep
je mee.

**Breekpunt opgevangen:** `factosim/train/migrate.py` zet v1-gewichten om in
plaats van ze weg te gooien. Nieuw obs-kanaal krijgt gewicht nul, de vier
duplicaat-acties worden gemiddeld met `+log(4)` op de bias, de klaar-actie
start op bias −10. Gemigreerde policy gedraagt zich daardoor aanvankelijk
identiek. De actie-afbeelding is getest (`tests/test_migrate.py`); **de
gewichtsoperatie zelf is nog niet gedraaid** — de laptop heeft geen torch.

---

### DEC-12 · 2026-08-06 · Spelregels op papier, nagekeken door een speler

`docs/SPELREGELS.md` legt alle 47 regels van de simulator vast in gewone
taal, met per regel wat het echte spel doet. Koen (kent Factorio) heeft ze
regel voor regel nagekeken; de bevindingen staan als N1–N17 in §10.

**Rationale.** De versimpelingen stonden wel in `ARCHITECTURE.md` §6, maar
implementeerder-first. Daardoor was niet toetsbaar of ze klóppen. Eén
nakijkronde leverde twee echte bugs, drie verkeerde constanten en drie
ontbrekende mogelijkheden op — dingen die anders pas in fase 3 boven water
waren gekomen.

**Werkafspraak die hieruit volgt:** een wijziging aan `sim.py` of `Config`
die het gedrag raakt, krijgt een regel in `SPELREGELS.md` en een oordeel
erbij. `ARCHITECTURE.md` §6 blijft de bron voor *wat* er versimpeld is;
`SPELREGELS.md` §9 rangschikt diezelfde keuzes naar *risico*.

**Bijvangst:** één regel in §6 bleek helemaal geen versimpeling — een
volgepakte belt staat in het spel óók stil (N12). Doorgestreept.

---

### DEC-11 · 2026-08-05 · Privé GitHub-repo via SSH, push vanaf de thuis-PC
**Beslissing:** de remote is `git@github.com:blankovertone/factorio.ai.git`,
privé (antwoord op Q6 en Q8). Authenticatie via SSH. De key wordt op de
thuis-PC opgezet; de laptop heeft er (nog) geen.
**Rationale:** privé omdat het project game-assets en `data.raw`-dumps gaat
raken; publiek maken kan later alsnog, andersom niet echt.
**Gevolg:**
- **Vanaf deze laptop kan niet gepusht worden** — `ssh -T git@github.com`
  geeft `Permission denied (publickey)`. Commits blijven lokaal en bereiken
  de thuis-PC via de OneDrive-sync (DEC-10).
- De eerste push komt dus van de thuis-PC. Tot dat moment is OneDrive de
  enige kopie van de geschiedenis.
- Wil de laptop later zelf pushen: ed25519-key genereren en de publieke
  key in GitHub → Settings → SSH keys zetten. Alternatief is de remote op
  HTTPS zetten; Git Credential Manager is al geconfigureerd en doet dan
  browser-auth.

### DEC-10 · 2026-08-05 · Map blijft in OneDrive; git synct per sessie
**Beslissing:** de projectmap blijft in OneDrive (antwoord op Q7). OneDrive
doet de continue sync tussen laptop en trainings-PC; GitHub krijgt ongeveer
één push per ontwikkelsessie. Geen live git-sync nodig.
**Rationale:** OneDrive geeft directe beschikbaarheid op beide machines
zonder push/pull-ritueel voor elke kleine wijziging. Git is er voor
versiegeschiedenis en reproduceerbaarheid, niet voor bestandstransport.
**Gevolg — twee dingen die hierdoor géén default meer zijn:**
- De venv mag **niet** in de projectmap staan: laptop is ARM64, PC is x64,
  en OneDrive zou de verkeerde binaries meesturen. Venv per machine buiten
  OneDrive.
- Trainingsartefacten (checkpoints, tensorboard) horen buiten OneDrive,
  anders sync je gigabytes. `scripts/train.py` krijgt een `--out`-flag.
- Discipline: nooit tegelijk op beide machines werken, en OneDrive laten
  uitsyncen vóór je git-commando's draait.
Uitgeschreven in [`docs/WORKFLOW.md`](../docs/WORKFLOW.md).

### DEC-09 · 2026-08-05 · Git-repo, code draait los van de machine
**Beslissing:** het project komt in git (antwoord op Q4). Lokale repo
aangemaakt, `.gitignore` sluit checkpoints, `data.raw`-dumps en
game-assets uit.
**Rationale:** RL-resultaten zijn niet reproduceerbaar zonder commit-hash
bij de run, en de code moet op de trainings-PC draaien zonder handmatig
kopiëren.
**Gevolg:** elke experimentconfig krijgt de commit-hash mee. Remote nog te
kiezen (Q6), map staat nog in OneDrive (Q7).

### DEC-08 · 2026-08-05 · Doorvoer is nu geen probleem — geen numba in fase 1
**Beslissing:** geen numba of Rust in fase 1 (antwoord op Q5). Blijft staan
voor fase 4, DEC-03 ongewijzigd.
**Rationale:** gemeten op deze laptop (F6): 1M env-steps op t1 kost ~32
min, op t3 ~15 min. Een PPO-run van 2–5M env-steps is dus 1–3 uur hier, en
minder op de trainings-PC. Dat is werkbaar. Bovendien ligt er nog 3,4×
gratis in `settle_ticks` (F7) vóór een herschrijving nodig is — eerst dat
oogsten, dan pas naar de compiler kijken.
**Gevolg:** fase 1 kan direct starten. Herzien zodra grids groter worden
of het curriculum langer.

### DEC-07 · 2026-08-05 · Factorio 1.1 is de referentie, raketlancering = v1
**Beslissing:** v1 ent op Factorio 1.1 (antwoord op Q4-versie). Doel van v1
is een raketlancering — dat is "uitgespeeld" in 1.1. Factorio 2.0/2.1 met
Space Age, ruimteschepen en andere planeten is een volgende versie.
**Rationale:** 1.1 is een afgesloten, stabiel doel met een duidelijke
eindconditie. 2.0 heeft andere productsamenstellingen maar dezelfde
kernmechanica, dus het werk transfereert.
**Gevolg:** `docs/FACTORIO-DATA.md` richt zich op 1.1. De techtree naar de
raket is de scope-bepaler voor fase 4 en verder.

### DEC-06 · 2026-08-05 · Einddoel is een neuraal netwerk dat het echte spel uitspeelt
**Beslissing:** het einddoel is een agent die via een neuraal netwerk
Factorio speelt en het spel uitspeelt met een raketlancering (antwoord op
Q3). factosim is geen doel op zich maar het leertraject ernaartoe.
**Rationale:** dat maakt fase 3 (validatie tegen het echte spel) en fase 5
(interface met het spel) kernonderdelen in plaats van optioneel, en het
maakt realisme in fase 4 noodzakelijk in plaats van cosmetisch.
**Gevolg:** roadmap herschreven met de raket als eindpunt. De afstand
tussen "3 items op een 12×12 grid" en "raket" is groot en expliciet
benoemd in `docs/ROADMAP.md`.

### DEC-05 · 2026-08-05 · Training draait op een aparte PC met RTX 5080
**Beslissing:** trainen gebeurt op een aparte machine met een NVIDIA RTX
5080 en een Intel CPU (antwoord op Q1). Deze ARM-laptop blijft de
ontwikkel- en debugmachine.
**Rationale:** CUDA is nodig zodra het netwerk groter wordt; op de laptop
is torch CPU-only.
**Gevolg:**
- Ontwikkelen, tests en kleine runs kunnen gewoon hier — factosim heeft
  geen GPU nodig en geen Factorio-installatie.
- Op de 5080 verschuift het knelpunt: de policy-forward is dan snel en de
  **simulator wordt de bottleneck**, want die draait op de CPU. Daar wordt
  DEC-03/DEC-08 (numba/Rust) op termijn relevanter dan hier.
- Performance-metingen moeten opnieuw op die machine — F2 en F6 zijn
  laptop-cijfers.

### DEC-04 · 2026-08-05 · Docs gesplitst per bron
**Beslissing:** meetresultaten in `docs/FINDINGS.md`, ontwerp in
`docs/ARCHITECTURE.md`, fasering in `docs/ROADMAP.md`. README en CLAUDE.md
verwijzen, kopiëren geen cijfers.
**Rationale:** de oorspronkelijke README bevatte alles door elkaar. Cijfers
op meerdere plekken = stale cijfers zodra er getraind wordt.
**Gevolg:** één plek bijwerken na een meting.

### DEC-03 · 2026-08-05 · numpy blijft de referentie-implementatie
**Beslissing:** `sim.py` niet herschrijven in Rust/numba tot de logica
vaststaat (fase 4). De numpy-versie blijft daarna het ijkpunt waartegen een
snellere versie tick-voor-tick gevalideerd wordt.
**Rationale:** F2 laat zien dat het compute-bound is — een herschrijving
levert dus wél snelheid op, maar elke wijziging in de simulatielogica moet
dan twee keer. De logica verandert nu nog te vaak.
**Open:** Q5 kan dit naar voren halen voor alleen numba.

### DEC-02 · 2026-08-05 · Losse scripts naar package `factosim/`
**Beslissing:** `sim.py`, `env.py`, `tasks.py`, `render.py`, `bench.py`
verplaatst naar `factosim/`; `demo.py` naar `scripts/`.
**Rationale:** de bestanden gebruikten relatieve imports (`from .sim import`)
en de README documenteerde `python -m factosim.bench`, maar er was geen
package — de code was zoals hij stond niet uitvoerbaar.
**Gevolg:** `python -m factosim.bench`, `python scripts/demo.py` en
`python scripts/baselines.py` werken; alle drie gedraaid en gevalideerd.

### ~~DEC-01~~ · 2026-08-05 · Curriculum t1→t4 is verplicht, geen voorkeur
> **Vervallen 2026-08-06 door [DEC-15](#).** De concrete volgorde t1→t4 is
> vervangen door de basisladder. De redenering hieronder geldt onverminderd
> en is sterker geworden: op de oude t2 scoort random sinds F9 0 van 40 960.

**Beslissing:** trainen gebeurt in de volgorde t1 → t2 → t3 → t4, telkens
met de policy van de vorige task als startgewichten. Nooit direct op t4.
**Rationale:** F3 in [`docs/FINDINGS.md`](../docs/FINDINGS.md) — random
scoort 0 % op t3 en t4. Reward altijd nul = gradient nul = leert per
definitie niets, ongeacht learning rate of looptijd.
**Gevolg:** transfer tussen tasks moet werken; dat wordt expliciet gemeten
in fase 2 en niet aangenomen.

---

*Last Updated: 2026-08-06*
