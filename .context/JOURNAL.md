# Journal — Factorio.AI

Werklog per dag. Nieuwste bovenaan.

**Gerelateerd:** [todo.md](todo.md) ·
[decisions.md](decisions.md)

---

## 2026-08-12 — Sessie 12: geen enkele run, en de grootste koerswijziging tot nu toe

Een sessie zonder training en zonder meting. Koen stelde de opzet zelf ter
discussie en de uitkomst is dat de tegel-voor-tegel RL-lijn niet verder gaat.

### Work completed

- **`docs/architect/ARCHITECT.md`** geschreven — drie lagen (architect / blok-catalogus /
  builder), het poortcontract als koppeling, welke modules er nodig zijn, en
  wat de sim daarvoor mist. Niets van gebouwd
- **Q16–Q21** in `decisions.md` gezet, met een verwijzing naar §10 van dat
  document. Bewust géén DEC: het ontwerp ligt er, het oordeel niet
- `scripts/demo.py` als sanity check: 24 platen, klopt met F1

### Environment & installations

| Tool | Versie | Locatie | Doel |
|---|---|---|---|
| — | — | — | niets geïnstalleerd |

**Stuk gevonden:** `.venv` (de CUDA-omgeving) start niet meer —
`No Python at 'C:\Users\koenv\AppData\Local\Programs\Python\Python312\python.exe'`.
De basis-Python waar de venv naar wijst is weg. `.venv-werk` (cpu) werkt wel;
daar is de demo op gedraaid. **Trainen kan nu niet.**

### Meetresultaten

Geen. Er is deze sessie niets gemeten, dus er gaat niets naar
`docs/FINDINGS.md`. De cijfers die in het gesprek gebruikt zijn (F44, F45,
F53–F58) stonden er al.

### Decisions made

Geen DEC. Wel een richting waar Koen zich achter uitsprak: **de huidige opzet
gaat niet verder** — "we zijn het zodanig aan het verfijnen voor enkel nog
maar belts dat elke extra item dat er bij komt extra parameters gaat nodig
hebben." Vastleggen als DEC zodra Q16–Q21 beantwoord zijn.

### Waar het gesprek op uitkwam

- **De agent was blind door een keuze van ons, niet door een eigenschap van
  RL.** De conv-head ziet 7×7 (bereik 3); de Linear-kop die vervangen werd,
  zag het hele bord. `--head-dilations` lost het op en staat sinds F43 op
  default uit. Koen bracht dit al vroeg in; het is pas in sessie 11 gemeten
  (F56). Dat is de kern van zijn bezwaar en het klopt
- **F44 is het sterkste tegenbewijs tegen "AI kan dit niet"**: gedragskloning
  van de scripted agent gaf 100 % accuracy op precies de afstanden waar PPO
  nul scoorde. Het netwerk kán het; PPO vindt het niet
- **Maar de schaalzorg blijft staan.** Elke trede had een kanaal of een
  hyperparameter van ons nodig (F37, F41, F53, F55). Dat is geen systeem dat
  zichzelf opschaalt naar veertien lagen
- **`ScriptedAgent` verslaat de policy op elke task** (I.002: 1,0000 tegen
  0,1709). Op de huidige schaal is het antwoord op "hebben we AI nodig" dus
  meetbaar nee. Daaruit volgt een ontwerpregel: een task verdient zijn plaats
  alleen als scripten duur is

### Wat Koens eigen Factorio-AI blootlegde

Het belangrijkste van de sessie kwam aan het eind. Zijn werkende opzet in het
echte spel had géén blok-ontwerper: een vast **blueprint-boek**, gebouwd door
**drones**, met een selectieregel erboven. De volgorde was **demand-pull**
(controleveld → science-stations die kleuren requesten → red/green → ijzer en
koper → mijnveld) en de plaatsing een **spiraal naar buiten**.

Dat maakte §2 en §3 van het document meteen te zwaar; beide zijn herschreven.
En het legde bloot dat zijn stations hun invoer **requesten** — transport liep
dus via logistiek, niet via geroute belts. Onze sim kent alleen belts, dus we
zijn twaalf sessies bezig geweest met de moeilijkste transportvariant (Q21).

### Blockers / issues

- **`.venv` is stuk** — geen training mogelijk tot dat hersteld is
- **Q16 is de beslissende vraag**: als de builder een routing-algoritme wordt
  en transport via requests loopt, blijft er geen lerende component over. Dat
  verandert het einddoel in `CLAUDE.md` en hoort expliciet te gebeuren
- `CLAUDE.md` beschrijft nog het oude einddoel ("een neuraal netwerk dat
  Factorio uitspeelt") en sluit niet aan op `ARCHITECT.md`

### Next steps

- [ ] Koens oordeel op Q16–Q21, te beginnen bij Q21 (belts of requests)
- [ ] Daarna pas: DEC voor de koerswijziging + `CLAUDE.md` herschrijven
- [ ] De eerste toets uit `ARCHITECT.md` §8 — demand-pull-lus met drie
      handgemaakte blokken, doel GEAR, geen GPU

---

## 2026-08-11 — Sessie 11: de I-ladder, de pijlen los getoetst, en een tegenwerping die raak was

De dag begon met H.001 afmaken en eindigde bij een ontwerpvraag over de raket.
Twee dingen zijn wezenlijk: de richtingkanalen zijn nu los gemeten (F55/F56),
en de I-ladder staat er met een taak die twee ketens vraagt (F57).

### Wat er gebouwd is

- **Twee richtingkanalen** in de observatie (v6, 23 kanalen): `k_doel_dy` en
  `k_doel_dx`, relatief en geschaald op [-1, 1]. Migratie zet ze op nul, dus
  oude checkpoints laden gewoon door
- **`--geen-doelrichting`**: kanalen op nul in plaats van weg, zodat de
  netwerkvorm identiek blijft en een vergelijking puur de INFORMATIE meet
- **I.001** — drill en kist volledig vrij op het bord, alle vier de
  richtingen, route via BFS (dus U-vormen en omwegen zitten erin)
- **I.002** — I.001 met een furnace ertussen: erts → plaat, twee ketens,
  vier inserters, een coal-bron die niet leegraakt
- **I.003** — I.001 zonder de pijlen. Een echte task en geen losse vlag,
  anders boekt de administratie hem als I.001 (zoals bij de H6-runs gebeurde)
- **`scripts/ziet_de_logit_het_doel.py`** — interventiediagnose: verplaats de
  kist in de observatie en kijk wat er beweegt
- **`docs/architect/PLANNER.md`** — ontwerpvoorstel voor hoe de receptenboom bij de
  agent komt. Niets van gebouwd

### Wat er gemeten is

- **H.001 volledig opgelost via hyperparameters** — 0,4539 → 0,6631
  (`n_envs` 128) → 0,8320 (`ent_coef` 0,03) → **0,9941** (`ent_coef` 0,10).
  Van 7/12 naar 12/12 windrichtingen, geen kanaal toegevoegd
- **I.001 op 0,9834** (3M, warm) — F54
- **De pijlen los getoetst** (F55): warm +50,7 pp, koud +3,1 pp. Bij iteratie
  1, vóór enige training: 0,500 mét tegen 0,234 zonder — de helft van de
  overdraagbare prestatie zit in die twee kanalen
- **Waarom ze werken** (F56): verplaats de kist en de bouw-logit verandert
  **exact 0,000** zodra hij buiten bereik 3 ligt, terwijl de value met 1,2–5,0
  meebeweegt. De critic leest het hele bord, de conv-actor een venster van 7×7
- **I.002**: scripted 100 % over 3 seeds en alle vier de richtingen, random
  vloer 0,0017, eerste warme run greedy 0,1709 (F57)
- **Checkpoints 460× kleiner** sinds de conv-head (F58): 19 960 947 → 42 578
  parameters, en 99,8 % daarvan is die ene actor-laag

### Waar het misging

- **Twee stille fouten in I.002**: de coal-bron en de kist-inserter mochten op
  de uitvoertegel van de drill landen, waar `_plaats()` ze overschreef met de
  voorgebouwde belt. Niets illegaals, geen melding, render zag er goed uit.
  Zichtbaar als 98,0 % scripted in plaats van 100 %. Zonder de verplichte
  plafondmeting vooraf was dit een trainingsresultaat geworden op een taak die
  2 % van de tijd onoplosbaar is
- **`--init` met een UNC-pad** faalt via bash (de leidende backslashes worden
  opgegeten). De runmap doorgeven werkt wel
- **Een claim in `PLANNER.md` was onjuist.** Er stond dat de sprongen "telkens
  zonder één hyperparameter" kwamen. Koen weerlegde dat met de H.001-tabel
  hierboven. Gecorrigeerd: het zijn twee assen die verschillende problemen
  aanpakken — `ent_coef` loste exploratie op, de kanalen informatie
- **De verlenging van I.002 naar 2M** is op 562k afgebroken;
  `2026-08-11-1520-I002-warm-2M` bevat alleen een `metrics.csv`

### Waar we staan

Fase 1 is voorbij: het leert, en op een taak zonder enige parametrisering van
ons (I.001, 98 % van het plafond). De open trede is I.002 — twee ketens
achter elkaar, en dat is een kwalitatief andere vraag dan alles ervoor. Het is
ook de atomaire eenheid van de receptenboom: drill → furnace → kist ís
`ore → plate`, één knoop.

### Volgende keer

1. I.003 met `--head-dilations 4 4` op 500k (~6 min) — is bereik 3 de volledige
   verklaring van 0,391 tegen 0,898, of speelt er meer? Dat antwoord bepaalt
   of het afstandsveld-idee (GPS-kanaal, `PLANNER.md`-gesprek) nodig is
2. I.002 doortrekken vanaf `2026-08-11-1505-I002-warm`
3. Eventueel: de planner-toets op de mini-boom `ORE → PLATE → GEAR`
   (`PLANNER.md` §8) — een dag, geen GPU

---

## 2026-08-09 — Sessie 10: het masker gerepareerd, de conv-head aan het werk, en twee ladders erbij

Lange dag met een omslag halverwege. De B/C-lijn liep dood op de architectuur;
de G-lijn haalde het plafond met een netwerk dat 2300× kleiner is.

### Wat er gebouwd is

- **Dynamisch actiemasker** (F37). `action_mask()` keek alleen naar het
  entiteitstype, niet naar de wereld. Gevolg: een getrainde policy plaatste
  *slechter dan random* — hij mikte 34 % van zijn zetten op cellen die hij
  zelf net gevuld had. Drie schakelaars, allemaal default uit:
  `--dyn-masker` (bezet/rand/erts), `--frontier` (grens aan iets),
  `--instroom` (alleen de kop van een keten — Koens voorstel, en veruit de
  sterkste: 576 → 66 → 4 acties per beurt)
- **Doelkanaal** in de observatie (v5, 21 kanalen): welke kist de bestemming
  is. Migratie `migreer_naar_nu()` doet v3 → v4 → v5 in één aanroep
- **Conv-actor-head** (`--conv-head`): `Conv2d(64→15)` in plaats van
  `Linear(9216→2162)`. 8.640 tegen 19,9M parameters, en bordonafhankelijk
- **Fast replace** (`--fast-replace`): belt over belt met andere richting,
  zoals in het spel. Gemeten: kost 0,9× — niet aanzetten
- **Twee ladders**: G.001–G.003 (lokaal bouwen, vier windrichtingen) en
  H.001 (de kist ligt naast de lijn, dus de keten buigt af)
- **Gereedschap**: `scripts/runs_index.py` (runoverzicht met traces, hermeet
  de vloer zelf), `scripts/c002_per_afstand.py`

### Meetresultaten

**De omslag: taakopzet boven architectuur (F47, F48).** De conv-head loopt op
C.002 vast op 2,04× en dat is met budget, bereik, capaciteit én lr-schema niet
op te lossen — allemaal apart uitgesloten. Op G.001 haalt dezelfde kop
**100 % van het plafond**. C.002 vraagt om het hele bord te zien; G.001 niet.
De beperking zat in de taak, niet in het netwerk.

**Alle runs van die dag waren te kort (F45).** Eén miljoen env-steps is 1952
gradient-stappen; een Atari-run doet er 39.000. D4 ging van 3,06× naar
**4,80×** door alleen langer te trainen. F42, F43 en F44 zijn daarom
gemarkeerd: de metingen kloppen, de conclusies eruit niet.

**Transfer werkt — binnen een vorm (F50).** G.003, vloer 0,0051: warm 100 %,
koud 26 %. De koude run kreeg 80k steps lang exact niets. Warm stond bij de
eerste meting al op 95,7 %.

**Transfer werkt tegen bij een nieuwe vorm (F51).** H.001 introduceert een
bocht. Koud 76,7 %, warm 51,4 % — en het gat groeit met het budget. Beide
hebben offset 0 op 100 %; het verschil zit volledig in de bochten (64,9 %
tegen 26,8 %). De warme policy komt in 5M steps niet boven entropie 0,20.

**Eén seed is op deze ladders geen meting (F49).** Op G.002 lieten 2 van de 3
seeds één windrichting volledig vallen, en wélke verschilde per seed. De score
is per richting bijna binair, dus de uitkomst kan praktisch maar vijf waarden
aannemen.

### Waar het misging (en hoe het zichtbaar werd)

Vier stille fouten, alle vier gevangen door een test of een controlemeting:

| fout | gevonden door |
|---|---|
| `CheckpointAgent` haalde het masker één keer op bij aanmaak | trace toonde 0 erts waar de training 1,0000 meldde |
| `baselines()` mat de vloer zónder de maskervlaggen | C.002 stond met 6,09× in de tabel waar 2,46× hoort |
| drie tests wezen het uitvoerkanaal aan als `n_channels - 1` | doelkanaal kwam erachter → keken naar de verkeerde kaart |
| H.001 bochtcel wees bij offset −1 van de keten áf | `ScriptedAgent` haalde 0,68 in plaats van 1,0000 |

Die laatste is het leerzaamst: `place()` accepteert een verkeerd gedraaide
belt, de render ziet er goed uit, en de kist blijft leeg. Per patroon
uitgesplitst was het meteen duidelijk (offset −1 op exact 0 %); het gemiddelde
verborg het volledig.

### Waar het staat

`experiments/traces/runs.html` — 26 runs met vlaggen, steps, helling en per
run een geslaagde en een mislukte trace. Een **↑** markeert een run die aan
het eind nog steeg, en dus een tussenstand is en geen eindpunt.

### Volgende

Twee extra seeds op H.001, koud en warm, met evenveel steps als seed 1 kreeg —
om te scheiden of het gat van 21 procentpunt een trend is of seed-ruis.

---

## 2026-08-08 — Sessie 9: vijf verklaringen getoetst, vijf keer nul

### Wat er gebouwd is
- **Ladder ingekort** (DEC-22): B.005 t/m B.013 weg, het oude B.014 werd
  B.004. Ze waren gebouwd vóór er één van getraind was; de ladder groeit
  voortaan taak voor taak
- **De furnace is een burner** (DEC-23): `COAL` als vijfde item, `fuel` in
  ticks, `chest_bron` — een kist die levert in plaats van verzamelt. 667 ticks
  per coal, 13 platen per coal, allebei uit de wiki (F32). **F1 blijft 24
  platen**, gemeten
- **B.004** = de plaatketen: alles staat er behalve twee inserters. Vloer
  0,010 %, plafond 1,000
- **Klaar-bonus genormaliseerd** op `min_zetten` (DEC-24): optimaal stoppen
  geeft altijd de volle bonus, of dat nu in beurt 2 is of beurt 3. Te vroeg
  stoppen is dubbel afgevangen
- **Gereedschap**: `--resume` (optimizer + step-teller reizen mee),
  `--grid`, `--transport-bonus`, `--dode-belt-straf`, en migratie v3→v4 die
  ook Adam's momenten meeneemt

### Meetresultaten — B.003 loopt vast, en we weten nu waaróp niet

**F31, F33, F34.** Vijf verklaringen getoetst:

| Hypothese | Uitkomst |
|---|---|
| Te weinig budget | **logaritmisch**: +0,058 per verdubbeling (1M → 2M → 4M). 8 miljard steps nodig voor 1,0 |
| Warm start helpt | **koud is even goed** (0,268 tegen 0,238). De ketting draagt niet — dit raakt SC2 |
| Bereik/schaal van het netwerk | **overal exact ~20× de vloer** (8×8: 18,7× · 10×10: 20,2× · 12×12: 20,0×). Geen knik, dus geen memoriseergrens en geen zichtprobleem |
| Curriculum-vooroordeel ("rij 7") | **geen verschil** per rij |
| Dichter beloningssignaal | **geen verschil** op B.005 (0,06 tegen vloer 0,038) |

**Wat hij leert is een grove heuristiek die de zoekruimte 20× verkleint**, en
verder niets. Dat 8×8 er goed uitziet (0,835) komt doordat 20× een hoge vloer
daar bijna 1,0 is — niet doordat hij het begrepen heeft.

**F34 is het scherpste inzicht:** op B.001–B.003 is *"één tegel ernaast"*
precies even waardeloos als *"de verste hoek"* (0,24 tegen 0,27, juist 37,90).
Die taken zijn **intrinsiek binair** — er is geen tussentoestand om te
belonen, dus geen reward-vorm maakt er een helling van. Dat verklaart achteraf
waarom niets hielp.

### Blockers / issues
- **De transport-bonus stond veel te laag.** Koens meting: bij random is de
  winst 0,59 tegel per episode, dus bij 0,05 een bonus van **0,03** tegen een
  `first_item_bonus` van 5,0 — zes tienden van een procent. Mijn schaal was
  gebaseerd op de scripted keten (137 tegels), niet op wat een leerling haalt
- **Loopt nu:** B.005 met `--transport-bonus 0.4`, 1M, 3 seeds.
  Vergelijkingspunt: 0,0625 / 0,0742 / 0,0508 zonder bonus
- **Entropie is de betrouwbaarste metriek**, niet `frac_nonzero` (Koen). Op
  B.001–B.003 zakte die naar 2,4–3,1 zodra er iets te leren viel; op B.005
  zonder werkende beloning bleef hij op 5,2 van maximaal 6,36
- **Het echte gat:** bij random komt in **88 % van de werelden geen enkele
  tegel vooruit**. Een hogere bonus maakt de beloning ná de eerste goede zet
  groter, maar verandert niets aan de kans dat je hem zet

### Next steps
- [ ] Uitkomst van `--transport-bonus 0.4` lezen op **entropie**
- [ ] Werkt dat niet: **aansluiting belonen** in plaats van transport — een
      belt die grenst aan de keten en de goede kant op wijst geeft signaal bij
      de eerste zet, wat transport per definitie niet doet
- [ ] Of **van de scripted agent leren** (nabootsen, dan PPO). We hebben een
      perfecte oplosser die we alleen als meetlat gebruiken
- [ ] `torch.use_deterministic_algorithms` staat nog steeds open (F26)

---

## 2026-08-07 — Sessie 8: eerste echte training, en de ladder ingekort

### Work completed
- **B.001 getraind, 3 seeds** — `frac_nonzero` **1,000 ± 0,000** tegen een
  vloer van 1,03 %. SC1 staat weer, nu op v3 mét palette (F19). Runmap
  `2026-08-07-B.001-v3-palette`, gewichten op de share
- **De wereldruimte per task geteld** (F20) na Koens observatie dat de tasks
  "quasi elke keer hetzelfde" zijn. Hij had gelijk: vier tasks hadden **één**
  wereld, de "variabele" tasks **81**, en de twee breedste 645
- **B.004, B.006, B.010 uit de ladder** (DEC-19). Eén wereld betekent dat drie
  seeds alleen de netwerkinitialisatie meten. Hun component blijft gedekt door
  B.005, B.007 en B.011. Ze staan nog in `TASKS`, want er hangen metingen aan
- **De kolommen los** (DEC-20): ertsveld op kolom 0–6, kist op 5–11 in plaats
  van vast op 1 en 10. Alle geldige combinaties in één tabel (`OPZETTEN`,
  2 268 stuks) waar een task uniform uit trekt. `_keten()` bouwt het
  horizontale stuk nu met een masker — met variabele kolommen is dat niet in
  elke wereld even lang
- `seed_streams()` pint de random-stroom nu op `sorted(TASKS)` in plaats van
  op `CURRICULUM`. Zonder die wijziging had het inkorten van de ladder
  stilletjes elke floor van F18 op een andere stroom gezet
- **SC2 herschreven** (DEC-18, Koens beslissing om geen koude runs meer te
  draaien) en het doelwit verschoven van B.004 naar B.013

### Environment & installations
Geen.

### Meetresultaten
**F19** (SC1 op v3), **F20** (wereldruimte per task), **F21** (28× meer
werelden, vloer blijft staan) in [`docs/FINDINGS.md`](../docs/FINDINGS.md).

Het zwaarste cijfer: **de vloer verandert niet door meer variatie.** B.007,
B.008, B.009 en B.011 hebben 28× zoveel werelden en een vloer die binnen de
ruis gelijk blijft. Memoriseren wordt onmogelijk zonder dat starten moeilijker
wordt — dat was de open vraag bij het voorstel.

Onverwacht: **B.005 kwam los van exact nul** (0 → 0,415 %). Met variabele
kolommen kan de keten kort zijn, en dan is er één belttegel nodig in plaats
van vijf. Eén task minder die van warm start afhangt.

### Decisions made
- **DEC-18** — geen koude runs meer; transfer bewijs je met bereikbaarheid
- **DEC-19** — tasks met één wereld horen niet in de ladder
- **DEC-20** — de kolommen variëren mee

### Blockers / issues
- **B.003 ging van 1,226 % naar 1,621 %** en dat is onverklaard. Zelfde
  richting als de B.008-sprong die sinds F15 open staat; vermoedelijk
  ketenlengte, niet gemeten
- `illegal_rate` blijft 0,21–0,27 in de B.001-run. Ongewijzigd sinds F10
- B.003 t/m B.013 wachten nog steeds op Koens oordeel (thema C) — en de
  traces zijn sinds DEC-20 verouderd, die moeten opnieuw

### Vervolg dezelfde dag — B.002 getraind, en het loopt vast

- **B.002 warm gestart vanaf B.001: 0,670 ± 0,092** tegen een vloer van
  1,37 % en een plafond van 1,000. Hypothese was ≥ 0,95, dus **verworpen**
- **De warm start werkt wel**: de eerste iteratie staat al op 0,17–0,21,
  precies de 16,4 % die F17.2 mat voor de ongetrainde overdracht
- **Uitgesplitst per gatpositie is het beeld hard** (F22): de policy kent 3,
  3 en 4 van de 5 posities en scoort 0,000 op de rest — onder de random
  vloer. Hij zoekt niet, hij kent antwoorden. De 3/5, 3/5, 4/5 komen exact
  overeen met de trainingsscores, dus twee onafhankelijke metingen zeggen
  hetzelfde
- **De oorzaak is architectureel, niet een hyperparameter.** De actor-head is
  één FC-laag van 9216 → 2162 en leert per positie een apart pad. Vijf
  posities lukken al niet; B.003 heeft er 10 603. De gefactoriseerde head uit
  `ARCHITECTURE.md` §Actie is daarmee geen fase-2-optimalisatie meer maar de
  voorwaarde om verder te komen
- `q9_gap.py` (E.001) bleek verouderd: zoekt `checkpoint-v2.pt` en gaten op
  x = 2–7, terwijl de belt nu op x = 4–8 ligt. De meting is apart gedaan

### Vervolg — de klaar-bonus, en twee dingen die eronder vandaan kwamen

Koens vraag: gebruikt de agent zijn zes beurten altijd op, of stopt hij als
het af is? Gemeten: **hij zegt nooit klaar en strooit belts door het veld** —
gat gedicht in beurt 1, daarna vijf beurten rommel. `KLAAR` is namelijk een
**gedomineerde actie**: nul opbrengst, net als een nutteloze plaatsing, maar
hij sluit alle latere zetten uit.

- **Klaar-bonus gebouwd** (`env.klaar_bonus`, default 0 = uit):
  `bonus × (build_steps − beurt) / (build_steps − 1)`, en **alleen als er
  geproduceerd is**. Die voorwaarde is wat het ongevaarlijk maakt: zonder
  haar is meteen stoppen op een task met 1 % vloer lucratiever dan proberen
- **E.002 mislukt** (F25): `klaar_rate` bleef exact 0. Niet de bonus was te
  klein — de warm start had P(KLAAR) op **2,8 × 10⁻¹⁰** gedrukt, dus de actie
  werd nooit gesampled. Inzicht: het palette-masker *beschermt* ongebruikte
  acties (geen gradient), terwijl `KLAAR` altijd mocht en daarom actief
  vermorzeld werd
- **E.003 werkt** (Koens idee: de bonus vanaf B.001 introduceren, dan is de
  policy nog bijna uniform). `klaar_rate` 0,998 / **0,000** / 1,000 en
  `klaar_beurt` 2,41 / — / 2,14. Twee van drie seeds; seed 1 vindt de actie
  nooit. `frac_nonzero` blijft 0,996–1,000, dus de hoofdtaak lijdt er niet
  onder
- **F26 — runs zijn niet reproduceerbaar.** Twee runs met identieke task,
  seed, budget, warm start én reward gaven 0,9883 en 0,6230. CUDA-
  nondeterminisme. Dit raakt élke vergelijking die we vandaag gedaan hebben;
  `torch.use_deterministic_algorithms` staat op de todo
- **`illegal_rate` was vervuild** en is gerepareerd: wie klaar zegt kan niets
  meer fout doen, dus de metriek daalde door stoppen in plaats van door beter
  plaatsen. Noemer is nu `mocht_plaatsen`

### Afloop — de klaar-bonus werkt, en de meetlat is bijgesteld

Alle eerdere runs verwijderd (ook van de share) en opnieuw begonnen met de
bonus vanaf B.001, zoals Koen voorstelde.

| Run | Uitkomst |
|---|---|
| **B.001, 400k, bonus** | `klaar_rate` **3 van 3 seeds**, `klaar_beurt` **2,01/2,01/2,00** = het minimum. `frac_nonzero` 0,998 (F27) |
| B.002, 500k, bonus, warm | 11/15 posities · klaar overgeërfd op 0,99 bij iteratie 1 (F28) |
| B.002, 500k, controle | 12/15 posities · `klaar_rate` 0,00 — zonder bonus verdwijnt het gedrag (F29) |
| **B.002, 1M, bonus** | **14/15 posities**, gelijk aan zónder bonus. `klaar_rate` 0,81/1,00/0,99, `klaar_beurt` 2,00 (F30) |

- **De bonus kost geen eindkwaliteit** en levert een gedrag op dat *perfect*
  met succes correleert: vijftien cellen in de per-positie-tabel, vijftien
  keer dezelfde waarde in de score-rij en de klaar-rij. Seed 0 kent x = 4 niet
  en zwijgt daar als enige
- **Koens E.004-diagnose klopte** (overerven → afleren → leren, alle drie de
  seeds), maar de voorgestelde remedie grijpt niet aan: de opbrengst op B.002
  is `[0]` of `26`, ook met `settle_ticks=0`. Proportioneel = drempel
- **`frac_nonzero` op B.002 is een telling, geen schaal** (F29): zes mogelijke
  waarden, één positie = 0,2. Dat verklaart F26 achteraf — die "ruis" was
  5-van-5 tegen 3-van-5. `scripts/b002_per_gat.py` rapporteert nu per positie

### Gereedschap dat er nog bij kwam

- **`--resume`** — een verkennende run is geen weggegooid werk meer:
  gewichten, **optimizer-state** en step-teller reizen mee, en de
  lr-annealing loopt door. `--total-steps` is bij een vervolg het totaal, want
  `anneal_lr` schaalt erop; zonder die afspraak springt de lr bij elke
  voortzetting terug omhoog. Twee tests bewaken dat
- **`scripts/b002_per_gat.py`** — B.002 per gatpositie in plaats van als
  gemiddelde, plus de klaar-kolom ernaast
- **`.gitignore` rechtgezet:** `experiments/runs/` stond erin met als reden
  "groot", maar sinds de gewichten op de share staan is een runmap 244 kB
  tekst. Daardoor stond geen enkele run ergens anders dan op deze schijf —
  precies wat Q12 heette op te lossen

### Next steps
- [ ] **`torch.use_deterministic_algorithms(True)`** en meten wat het kost.
      Zolang dit uitstaat is een verschil kleiner dan twee posities niet toe
      te schrijven. **Urgenter bij B.003**: daar is `frac_nonzero` een echte
      continue fractie (10 603 werelden) en valt ruis niet meer weg te
      verklaren als korreligheid
- [ ] **DEC voor de klaar-bonus** als standaard (voorstel ligt er, F27/F30)
- [ ] Traces zijn vernieuwd; Koen kan de nieuwe tasks nakijken (thema C)
- [ ] B.003 — 10 603 werelden, de eerste task waar memoriseren niet kan

---

## 2026-08-07 — Sessie 7: het palette

### Work completed
- **Het palette gebouwd** (DEC-16): elke task deelt alleen de entiteitstypes
  uit die hij zelf uit de keten weglaat. Mechaniek is **action masking** —
  `env.action_mask()`, toegepast in `ppo.py` (rollout én update), in
  `evaluate()`, in `trace_episode.py` en in `random_actions()`. De policy
  houdt zijn 2162 logits, dus de netwerkvorm blijft gelijk en warm start
  blijft één `load_state_dict`
- **Het palette volgt uit de task**, afgeleid uit `weglaten`/`extra` in
  `tasks._step`. Een los in te stellen palette kan iemand vergeten mee te
  verbreden, en dan is een task onoplosbaar zonder dat iets dat meldt
- **De hele ladder opnieuw gemeten** met én zonder palette, uit dezelfde
  random-stroom per task (`baselines.py --palette both`, nieuw)
- Testsuite **177 → 216**, groen. De twee die ertoe doen: de scripted agent
  mag op geen enkele task een geweigerde actie kiezen, en zonder palette is de
  random-trekking bit-identiek aan die van vóór vandaag — anders was F13/F15
  niet meer te reproduceren
- Het palette gaat mee in `config.json` van een run
- **Terminologie gelijkgetrokken tussen code en tekst.** "trede" heet nu
  overal `task` — de code zei dat al (`tasks.py`, `class Task`, `--task`).
  Bewust niet `step`: dat woord is bezet door `build_steps`, `env-steps`,
  `sim.step()`. "palet" → `palette`, "masker" → `action_mask()`. Regel plus
  woordenlijst in `.claude/rules/code-style.md` §Taal

- **Checkpoints naar de share.** `default_ckpt_root()` wijst nu naar
  `\\192.168.0.175\home\sim_telemetry_data\factosim\checkpoints` in plaats
  van `%LOCALAPPDATA%`. Reden: een checkpoint bestond alleen op de machine
  die hem trainde, en het curriculum vraagt juist dat B.002 warm start vanaf
  B.001 — die twee hoeven niet dezelfde machine te zijn. `--ckpt-out` blijft
  de ontsnapping buiten het netwerk, en `checkpoint.txt` in de runmap wijst
  ongewijzigd naar het bestand. Getest: run schrijft 76,1 MB naar de share,
  en een warm start van B.002 vanaf dat checkpoint werkt

### Environment & installations
Geen installaties. Gedraaid op de trainings-PC (`.venv`, torch 2.13.0+cu130).
Nieuw in gebruik: de share `\\192.168.0.175\home\sim_telemetry_data` voor
checkpoints — bereikbaar en schrijfbaar geverifieerd.

### Meetresultaten
**F18** en **F18.1** in [`docs/FINDINGS.md`](../docs/FINDINGS.md).

Het zwaarste cijfer: **de negen één-zet-tasks krijgen een 1,9× tot 14,7×
hogere vloer, de vier nul-tasks bewegen niet.** B.004 en B.005 blijven exact
nul over 20 480 potjes, B.012 en B.013 blijven op 1 à 4 treffers. Het palette
helpt precies de tasks die al leerbaar waren — warm start blijft de enige
route naar de andere vier.

Tweede cijfer, uit een smoke run (één seed, geen leerclaim): met het palette
legt de policy een **belt** op (7,5) en haalt 26 erts, waar hij gisteren een
inserter neerzette (F17.1).

### Decisions made
- **DEC-16** — het palette, als masker en niet als kleinere actieruimte

### Blockers / issues
- **`illegal_rate` blijft 0,34–0,43.** De policy herhaalt zijn zet zodra de
  belt ligt in plaats van `klaar` te zeggen. Het palette doet daar niets aan
  (F18.1); dat is een reward-experiment
- **Oude checkpoints zijn zonder masker getraind.** F5, F11 en F17 zijn
  daarmee geen directe vergelijking meer met wat er nu gemeten wordt
- **De multi-tile-beslissing van sessie 6 heeft nog steeds geen DEC.** Het
  nummer 16 is vandaag naar het palette gegaan; multi-tile wordt DEC-17
- B.008 (0,73 % → nu 1,96 %) blijft onverklaard uit F15 — thema C

### Next steps
- [ ] B.001 opnieuw meten mét palette, 3 seeds — dat is het nieuwe SC1-cijfer
- [ ] Daarna B.002, warm gestart vanaf B.001
- [ ] De ongemaskeerde vloer van B.001 uitsplitsen naar scorend type (toetst
      waarom de winst 1,9× is en geen 3,7×)

---

## 2026-08-07 — Sessie 6: entiteiten krijgen echte groottes

*Achteraf genoteerd op 2026-08-07; details staan in
[`docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md) §2 en DEC-17.*

### Work completed
- **Multi-tile entiteiten**: drill 3×3, furnace 2×2, assembler 3×3.
  Uitvoertegel = midden van één zijde. Q10 daarmee beantwoord
- Uitvoertegel als **19e observatiekanaal** — de agent hoeft anker +
  richting + grootte + de zijde-middenformule niet zelf af te leiden
- **Warm start**: `--init`, `init_state`, `laad_warm_start()` — de blocker
  van sessie 5
- Parallelle laddermeting (5,8×, F16), sprites + rotatie in de viewer,
  `--kies mislukt` in `trace_episode.py`, gewichten los van administratie met
  timestamp in de mapnaam (Q12)
- Spec eerst uitgeschreven en door Koen goedgekeurd, dán gebouwd. Zijn drie
  beslissingen: ertsveld blijft 2×2 · de agent ziet de uitvoertegel · furnace
  en assembler gaan in dezelfde stap mee
- Testsuite 154 → 177. Ankertest: alle groottes terug op 1×1 geeft exact de
  oude simulator terug
- torch 2.13.0+cpu en matplotlib in `.venv-werk` — de laptop kan nu ook
  trainen en plotten

### Meetresultaten
F15 (de ladder blijft staan), F16 (parallelisme), F17.1/17.2/17.3 (de smoke
run) in [`docs/FINDINGS.md`](../docs/FINDINGS.md). F1 staat nu op 24 platen.

### Blockers / issues
- Documentatie liep achter: `ARCHITECTURE.md` §Entiteiten en `SPELREGELS.md`
  (R0, R6, R8, R33, R34) zijn nog niet bijgewerkt, en de multi-tile-beslissing
  heeft nog geen DEC-nummer (wordt DEC-17)

---

## 2026-08-06 — Sessie 5: het curriculum herbouwd als basisladder

### Work completed
- **Migratie uitgevoerd en geverifieerd** (de openstaande blocker van sessie
  4). Alle drie de seeds omgezet; `frac_nonzero` blijft 1,000 en de
  tweede-drill-strategie van F5.2 overleeft. De gewichtsomzetting klopt dus,
  niet alleen de actie-afbeelding
- **Q9 beantwoord — en het antwoord is negatief** (F11): de policy heeft
  *"leg een belt op (7,5)"* geleerd, geen zoekgedrag. Met het gat elders
  scoort hij 0,0000 op alle drie de seeds, ónder de random vloer.
  `scripts/q9_gap.py` erbij
- **Curriculum herbouwd als B-ladder** (DEC-15): één component per task,
  vast en variabel als aparte assen. B.001 t/m B.013 gebouwd, met vloer en
  plafond gemeten. Namen zonder beschrijving — die staat alleen in
  `docs/CURRICULUM.md`
- **De keten is parametrisch** (`tasks._keten`): drill → omhoog/omlaag naar
  de kistrij → horizontaal. Vectorieel, geen loop over N. Met gelijke rijen
  komt er bit-identiek de oude layout uit, en dat is getest — anders zijn de
  bestaande metingen niet meer vergelijkbaar
- **`ScriptedAgent` volgt nu het doelplan van de task zelf** in plaats van
  een hardgecodeerde keten, zodat er geen tweede kopie van de layout bestaat
- **`scripts/traces_ladder.py`** — traces per task plus een index op
  `experiments/traces/index.html`; alle cijfers daarin uit de env afgeleid
- **Opgeruimd:** t2/t3/t4 weg, `t1_gap` → `b001`, 487 MB aan checkpoints
  (smoke-run + v1) verwijderd, 22 bestanden met verwijzingen bijgewerkt
- Testsuite **86 → 154**, groen

### Environment & installations
Geen.

### Meetresultaten
**F11** (coördinaat, geen concept), **F12** (B.002 heeft een eigen gradient +
de vloer is minder precies dan we hem opschreven), **F13** (de vloer valt van
een klif bij meer dan één zet), **F14** (0,8 van 20 cores, runtimes per
commando) — alle in [`docs/FINDINGS.md`](../docs/FINDINGS.md).

Het zwaarste cijfer: **vier van de dertien tasks hebben een random vloer van
exact nul**. Die zijn zonder warm start onleerbaar, ongeacht hyperparameters.

### Decisions made
- **DEC-15** — de basisladder vervangt t1–t4; DEC-01 vervalt (de redenering
  blijft, de concrete volgorde niet)
- **N18** in SPELREGELS — een inserter kan in de sim niet op de grond leggen,
  dus Koens inserter-ketting bestaat hier niet. Strenger dan het spel, dus
  toegestaan onder DEC-14
- Naamgeving: `B.001` voor tasks, `E.001` voor losse experimenten. Een
  nummer ligt vast zodra er een meting aan hangt

### Blockers / issues
- **Warm start bestaat niet.** `ppo.py:105` maakt altijd een vers netwerk.
  Zonder dat is een derde van de ladder onbereikbaar (F13) en is transfer
  niet te meten
- **B.003 t/m B.013 zijn gebouwd vóór Koen ze kon nakijken** — de omgekeerde
  volgorde van de afspraak in `docs/CURRICULUM.md`. Niets getraind, dus niets
  verloren, maar de goedkeuring staat open. Afspraak aangescherpt
- **19 van 20 cores staan stil** (F14). Verwacht, maar de laddermeting kan
  ~10× korter

### Next steps
- [ ] Warm start (`--init`) — voorwaarde voor alles
- [ ] Parallelisme: tasks in aparte processen
- [ ] Grafisch overzicht met resultaten per task
- [ ] De 13 tasks op realisme controleren, dan pas trainen

---

## 2026-08-06 — Sessie 4: nakijkronde tegen het echte spel

### Work completed
- **`docs/SPELREGELS.md` geschreven** — alle 47 regels van de simulator in
  gewone taal, expres opgezet om afgekeurd te worden. Koen (kent Factorio)
  heeft ze regel voor regel nagekeken; 17 bevindingen (N1–N17) in §10
- **Meetgereedschap om mee te kunnen kijken**: `factosim/explain.py`
  (acties en celtoestand in mensentaal), `factosim/trace.py` +
  `viewer.py` + `scripts/trace_episode.py` (schaakbord in de terminal,
  zelfstandige HTML met schuifbalk over de bouwstappen). Beide uit dezelfde
  trace, zodat ze niet uiteen kunnen lopen. Viewer in Chrome nagekeken
- **Twee echte bugs gevonden en gefixt** in `sim.py`: een inserter kon uit
  een drill pakken (gaf een 3-tegel-keten die Factorio niet kent), en bij
  samenvloeiende belts won de laagste index in plaats van de doorlopende belt
- **De klok geijkt** tegen 1.1 via de wiki: `furnace_ticks` 32→48,
  `inserter_ticks` 12→18, `assembler_ticks` 30→15. Drill en belt bleken al
  exact in verhouding te staan
- **Actie- en observatieformaat v2**: 3457→2162 acties (richting weg bij
  furnace/assembler/chest), 17→18 kanalen (beurtnummer), en een
  klaar-actie erbij
- **`factosim/train/migrate.py`** — v1-checkpoints omzetten in plaats van
  weggooien, zodat de SC1-run niet verloren gaat
- `docs/FACTORIO-DATA.md` was leeg en heeft nu drill, furnace, belt,
  inserter en assembler met een "echt vs factosim"-kolom

### Environment & installations
Geen. Torch staat nog steeds niet in `.venv-werk` — dat is precies waarom de
gewichtsmigratie hier niet gedraaid kon worden.

### Meetresultaten
F1 herijkt (35 → 23 platen), F3 herijkt, **F9** (de ijking en de twee bugs)
en **F10** (de illegale-zet-boete) nieuw in
[`docs/FINDINGS.md`](../docs/FINDINGS.md).

Het zwaarste cijfer: **t2 scoort 0 van 40 960 potjes** waar het eerst
0,016 % deed. De sluiproute die random daar gebruikte bestaat in Factorio
niet en is terecht weg — maar t2 heeft nu geen eigen gradient meer.

### Decisions made
- DEC-12 spelregels op papier, nagekeken door een speler
- DEC-13 actie- en observatieformaat v2, met migratie
- DEC-14 de sim mag strenger zijn dan het spel, nooit ruimer
- Q11 (layout-viewer) beantwoord en afgesloten; Q10 flink aangescherpt

### Blockers / issues
- **De gewichtsmigratie is nooit uitgevoerd.** Geschreven en de
  actie-afbeelding is volledig getest, maar de laptop heeft geen torch.
  Moet op de trainings-PC gedraaid en geverifieerd worden
- **SC1 is geen geldig vergelijkingspunt meer.** Dat resultaat staat op een
  andere actieruimte, observatie en klok. Opnieuw meten vóór fase 2
- **§9 van SPELREGELS (V1–V10) is nog niet nagekeken** — die bepaalt de
  volgorde van fase 3 en 4

### Next steps
- [ ] Trainings-PC: migratie draaien en verifiëren
- [ ] SC1 opnieuw meten op v2, 3 seeds
- [ ] §9 van SPELREGELS afmaken
- [ ] `illegal_rate` opnieuw meten nu de klaar-actie bestaat

---

## 2026-08-06 — Sessie 3: SC1 gehaald, meetgereedschap gebouwd

### Work completed
- **Eerste echte trainingsrun op t1**: 3 seeds, 512 envs, 500k env-steps op
  de RTX 5080. `frac_nonzero` 1,000 ± 0,000 → **SC1 gehaald** (F5.1)
- **Geverifieerd wat de policy daadwerkelijk bouwt** door de eindlayout te
  renderen — niet uit de curve afgeleid. Bleek een strategie die de
  scripted referentie verslaat (F5.2)
- **`docs/METRICS.md`** — uitleg van alle begrippen en van elke kolom in
  `metrics.csv`, met per metriek "wat je wil zien". Geschreven omdat de
  cijfers wel gemeten maar niet leesbaar waren voor wie er niet dagelijks
  in zit
- **`docs/CURRICULUM.md`** — de ladder t1→t4 uitgeschreven: wat elke task
  voorbouwt, wat de agent moet doen, hoeveel juiste zetten, en langs welke
  assen het moeilijker wordt. Met een statustabel om per run bij te werken
- **`scripts/plot_run.py`** — curves uit `metrics.csv`, met een berekende
  leerdrempel en het leermoment als verticale lijn in alle panelen
- Vier open vragen genoteerd: Q9 (coördinaat of concept), Q10
  (entiteitsgroottes), Q11 (layout-viewer), Q12 (administratie synct niet)

### Environment & installations
| Tool | Versie | Locatie | Doel |
|---|---|---|---|
| matplotlib | 3.11.1 | `.venv` (trainings-PC) | `scripts/plot_run.py` |

Nog **niet** geïnstalleerd in `.venv-werk` op de laptop — nodig zodra daar
geplot wordt.

### Meetresultaten
F5.1 (SC1), F5.2 (de tweede drill), F5.3 (criticus herstelt, illegale
zetten niet) in [`docs/FINDINGS.md`](../docs/FINDINGS.md). Run:
`experiments/runs/2026-08-05-t1_gap/`.

### Decisions made
Geen nieuwe DEC — er is gemeten, niet van koers veranderd. Wel vier open
vragen erbij (Q9–Q12).

### Blockers / issues
- **De experimentadministratie staat op één machine** (Q12).
  `experiments/runs/` is uitgesloten van de sync én gitignored, dus
  `config.json`, `metrics.csv`, `curves.png` en de run-README van de
  SC1-run bestaan alleen op de trainings-PC
- **Runmappen kunnen elkaar overschrijven** — `train.py:142` gebruikt
  `<datum>-<task>` zonder tijd
- `illegal_rate` loopt op naar 0,26–0,66; de boete weegt niet op tegen de
  beloning. Onschadelijk op t1, risico vanaf t2

**Opgelost deze sessie:** SSH-key op de trainings-PC opgezet en
`git push -u origin main` gedaan. `main` volgt `origin/main` — OneDrive is
niet langer de enige kopie van de geschiedenis. De laptop kan nog steeds
niet zelf pushen (geen key daar).

### Next steps
- [ ] Q9: t1-checkpoint evalueren met het gat elders — coördinaat of concept?
- [ ] Q11: `scripts/plot_layout.py` — visuele verificatie van een layout
- [ ] Q12: administratie scheiden van checkpoints
- [ ] Timestamp in de runmapnaam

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
  `env.py` + tasks). Geen bugs gevonden — het bestaande gedrag is nu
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
[`docs/FINDINGS.md`](../docs/FINDINGS.md). Baselines per task: F3.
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
