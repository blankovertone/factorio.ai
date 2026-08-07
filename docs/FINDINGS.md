# Meetresultaten

**Bron voor:** alle getallen over doorvoer, baselines en trainingsresultaten.
Andere documenten verwijzen hiernaar en kopiëren geen cijfers.

Format per meting: wat, hoe gemeten, uitkomst, wat het betekent.

> **Taaknamen.** F1 t/m F11 zijn gemeten op de oude ladder (`t1_gap` …
> `t4_scratch`), die sinds [DEC-15](../.context/decisions.md) vervangen is
> door de basisladder `B.001`, `B.002`, … Die metingen blijven hier staan:
> ze zijn de reden voor de herstart, en ze zijn nog steeds waar over het
> systeem zoals het toen was. `t1_gap` is inhoudelijk `B.001`; de andere
> oude tasks hebben geen tegenhanger in de nieuwe ladder.

---

## F1 — Simulator klopt op het happy path

**2026-08-05**, herijkt **2026-08-06** · `python scripts/demo.py`

Handmatig gebouwde keten drill → belt(5) → inserter → furnace → inserter →
chest, 10×12 grid, 1200 ticks.

```
tick=1200  chest={2: 23}
```

**23 platen.** Met `furnace_ticks=48` is de theoretische bovengrens
1200/48 = 25; het verschil is opstartlatentie (drill 30 ticks + belt-transit
+ inserter-swings). **Betekenis:** de keten drill → belt → inserter →
machine → inserter → chest werkt end-to-end. Dat is de minimumcheck vóór
elke training.

> **Was 35 tot 2026-08-06.** Gezakt naar 23 door het ijken van de timings
> tegen Factorio 1.1 — `furnace_ticks` 32 → 48 en `inserter_ticks` 12 → 18.
> Geen regressie maar een correctie; zie [`SPELREGELS.md`](SPELREGELS.md)
> §10 N5/N6 en [`FACTORIO-DATA.md`](FACTORIO-DATA.md). Vastgelegd in
> `tests/test_sim.py::test_demo_keten_levert_23_platen`.

---

## F2 — Doorvoer is compute-bound, niet overhead-bound

**2026-08-05** · `python -m factosim.bench` · Snapdragon X Elite X1E80100
(12 cores, ARM64), Python 3.11.9 **x64 onder emulatie**, numpy 2.3.4

> ⚠️ Deze meting draaide op een **x64-Python onder emulatie**. Native
> ARM64 is ~15 % sneller — zie F8. De baselines (F3), testresultaten (F4)
> en `frac_nonzero` in F7 zijn deterministisch en onafhankelijk van de
> architectuur.

| n_envs | env-ticks/s | wandtijd 300 ticks |
|---|---|---|
| 64 | 0,20 M | 0,10 s |
| 256 | 0,28 M | 0,28 s |
| 1024 | 0,28 M | 1,08 s |
| 4096 | 0,26 M | 4,78 s |

**Betekenis:** vlak van 256 tot 4096 envs. Er is dus geen per-env overhead
meer om weg te halen — de tijd zit in het rekenwerk zelf. Grotere batches
maken het niet sneller per tick, alleen efficiënter per policy-forward.

Dit is genoeg om alles te debuggen, maar het is niet de "miljoenen per
seconde" die je uiteindelijk wil. De conclusie is niet "optimaliseer nu",
maar: zodra de logica vaststaat is `sim.py` de referentie en herschrijf je
hem in Rust of numba. Zie [DEC-03](../.context/decisions.md).

> ⚠️ Deze meting is op de ARM-laptop. De eerdere schatting "op de 265KF
> waarschijnlijk 2–4× zo snel" is nog niet geverifieerd — zie open vraag
> Q1 in [`.context/decisions.md`](../.context/decisions.md).

---

## F3 — Random bouwen scoort nul op een leeg grid (belangrijkste resultaat)

> **Herijkt 2026-08-06.** De nakijkronde veranderde zowel de sim als de
> actieruimte, dus deze baseline is opnieuw gemeten. Zie F9.

**2026-08-06** · `python scripts/baselines.py` · 512 envs × 12 episodes,
seed 0, 12×12 grid, formaat v2

| task | kans dat random scoort | gemiddeld | max | was (v1) |
|---|---|---|---|---|
| `t1_gap` — één ontbrekende belt-tegel | **0,391 %** | 0,10 | 27 | 0,309 % |
| `t2_belt` — hele belt zelf leggen | **0,000 %** | 0 | 0 | 0,016 % |
| `t3_smelt` — furnace + inserters bouwen | **0 %** | 0 | 0 | 0 % |
| `t4_scratch` — leeg grid | **0 %** | 0 | 0 | 0 % |

**t1 omhoog** omdat de actieruimte kromp van 3457 naar 2162: een
willekeurige greep raakt de ene juiste belt-plaatsing 1,6× vaker.

**t2 naar nul, en dat is echt.** Nagemeten met 40 960 potjes per task
(1024 envs × 40 episodes, seed 0):

| task | geslaagd | van | kans |
|---|---|---|---|
| `t1_gap` | 221 | 40 960 | **0,540 %** |
| `t2_belt` | **0** | 40 960 | **0,000 %** |

Bij de oude 0,016 % zouden er ~6,5 geslaagde potjes verwacht zijn; er is er
geen één. **t2 heeft nu net zo min gradient als t3 en t4.**

De oorzaak is de sluiproute die in F9 verdween: t2 heeft drill, inserter en
chest voorgebouwd, en random kon daar scoren door een inserter naast de
drill te zetten — `drill → inserter → chest`, drie tegels. In Factorio kan
dat niet, dus het is terecht weg, maar het was wél het enige toeval waar t2
op dreef.

**Gevolg voor het curriculum:** warm start vanaf t1 is op t2 geen
versnelling meer maar een **voorwaarde**. Dat scherpt DEC-01 aan: t1 is nu
de enige task in het hele curriculum waar random signaal geeft.

De t1-cijfers 0,391 % (6144 potjes) en 0,540 % (40 960 potjes) zijn beide
seed 0; het tweede is de betere schatting — 24 tegen 221 geslaagde potjes.

**Betekenis — dit stuurt het hele plan.** PPO leert uit variatie in reward.
Is de reward altijd nul, dan is de gradient nul en leert het per definitie
niets: niet met een andere learning rate, niet met langer draaien, niet met
een groter netwerk. Rechtstreeks op t4 trainen is kansloos.

De 0,54 % op t1 is wél genoeg om uit te leren: bij 512 parallelle envs zie
je gemiddeld ~2,8 scorende episodes per batch, dus elke batch heeft signaal.

Daarmee ligt de volgorde vast: **t1 → t2 → t3 → t4**, elke keer met de
policy van de vorige task als startgewichten. Zie [DEC-01](../.context/decisions.md).
Sinds 2026-08-06 geldt dat voor t2 net zo hard als voor t3 en t4.

Let op de `max`-kolom: 27 items op t1. Als random per ongeluk de juiste
tegel raakt, produceert de keten daarna gewoon volop. Het probleem is puur
de kans om er te komen, niet de reward-schaal daarna.

---

## F4 — Simulator-invarianten vastgelegd

**2026-08-05**, uitgebreid **2026-08-06** · `python -m pytest` · **86 tests**,
allemaal groen (was 39, daarna 50)

Verdeeld over `sim.py`, `env.py`, de curriculum-tasks, de agents, de
vertaal- en traceerlaag, en de checkpoint-migratie. Drie daarvan zijn het
vermelden waard omdat ze eerder aannames of fouten waren:

- **Samenvloeiende belts** leveren precies één verplaatsing op, en
  deterministisch: de **doorlopende** belt gaat voor, en pas daarna beslist
  de index (F9). Was "laagste index wint" tot 2026-08-06.
- **Een inserter pakt niet uit een drill**, wel uit een furnace. Twee tests,
  omdat het verschil precies de bug uit F9 is.
- **t1 is aantoonbaar oplosbaar**: één belt op (7,5) plaatsen levert in
  alle envs productie op. Dat is de env-kant van F3 — als een agent t1
  niet leert, ligt het niet aan de task.

**Betekenis:** de simulator kan nu niet meer stil regresseren. Dat is de
voorwaarde om trainingsresultaten überhaupt te kunnen vertrouwen.

---

## F5 — Trainingsresultaten

| run | task | stappen | seeds | frac_nonzero | gem. items | vs baseline | map |
|---|---|---|---|---|---|---|---|
| 2026-08-05 | `t1_gap` | 500k | 0,1,2 | **1,000 ± 0,000** | 52,3 | random 0,0034 · scripted 1,000 / 26 | `2026-08-05-t1_gap` |
| 2026-08-05 | `t1_gap` | 50k | 0 | 0,996 | 26,8 | smoke — geen claim | `…-t1_gap-smoke` |

### F5.1 — SC1 gehaald: PPO leert t1 over 3 seeds

**2026-08-05** · 512 envs, 500k env-steps per seed, RTX 5080 · commit
`e9c1e06+dirty`

Alle drie de seeds bereiken `frac_nonzero = 1,000` (greedy én sampled),
tegen een random vloer van 0,341 %. Het leermoment — de env-steps vanaf
waar de curve blijvend boven de statistische drempel van 0,0112 zit — ligt
bij alle drie rond **9k env-steps**; convergentie naar 1,000 rond 50k.
Daarmee is **SC1 gehaald**.

### F5.2 — De policy verslaat de scripted bovengrens met factor 2

De agent haalt 52 erts waar de scripted referentie er 26 haalt. Geverifieerd
door de eindlayout te renderen: hij dicht niet alleen het gat, maar zet
**een tweede drill op (8,2) richting omhoog**, die op de bestaande belt
uitvoert en de aanvoer verdubbelt. De drill gaat vóór de belt — de goede
volgorde, want een drill heeft opstarttijd.

**Gevolg:** `ScriptedAgent` is geen bovengrens maar een referentie-oplossing.
Op `frac_nonzero` klopt hij nog wel als plafond (1,000 is het maximum), op
`mean_produced` niet meer.

Zichtbaar in de curves: seed 2 blijft tot ~170k env-steps op `mean_reward`
≈ 32 hangen (= 26 items + bonus, dus alleen het gat gedicht) en springt
dan naar ≈ 57 (= 52 items + bonus). Precies in die periode loopt zijn
entropy op in plaats van door te dalen — hij bleef exploreren en vond
daardoor de tweede drill.

### F5.3 — De criticus herstelt; de illegale zetten niet

Twee zorgen uit de smoke-run, nu over 500k steps beoordeeld:

- **`explained_var` was geen defect maar een transiënt.** Hij duikt tijdens
  het leren naar −250, en herstelt daarna volledig naar 0,81–0,88.
  `value_loss` piekt op ~700 en zakt naar ~1,5. De criticus werkt.
- **`illegal_rate` blijft hoog en stijgt zelfs**: 0,26 (seed 2) tot 0,66
  (seed 1) aan het eind. De agent heeft twee zinvolle zetten en vier
  beurten over, en herhaalt dan dezelfde plaatsing. Bij een boete van 0,05
  tegenover een beloning van 52 is dat rationeel gedrag. Onschadelijk op
  t1, kandidaat om te ontploffen zodra alle beurten nodig zijn (t2+).

**Wat dit resultaat niet zegt:** het gat zit altijd op (7,5) en de layout is
in elke wereld identiek. **F11 laat zien dat dat er volledig toe doet** — de
policy scoort nul zodra het gat ergens anders zit.

---

## F6 — Trainen is haalbaar zonder herschrijving

**2026-08-05** · random policy, volledige env-loop (obs + task + reset) ·
Snapdragon X Elite, laptop

| task | build_steps | ticks/episode | env-steps/s | 1M env-steps |
|---|---|---|---|---|
| `t1_gap` | 6 | 840 | ~510 | **~32 min** |
| `t3_smelt` | 16 | 1240 | ~1100–1430 | **~12–15 min** |

**Betekenis:** een PPO-run van 2–5M env-steps op t1 is 1–3 uur op deze
laptop, en minder op de trainings-PC. Dat is werkbaar om fase 1 mee te
doen — numba of Rust is nu niet nodig (DEC-08).

Merk op dat t1 **trager** is per env-steps dan t3, terwijl t1 de simpelere
task is. Dat komt door `settle_ticks`: bij 6 bouwstappen is 600 settle-ticks
71 % van alle gesimuleerde tijd. Zie F7.

> ⚠️ Laptop-cijfers, en bovendien onder x64-emulatie gemeten (zie het
> voorbehoud bij F2). Op de 5080-PC verschuift het knelpunt sowieso: de
> policy-forward gaat naar de GPU en de simulator (CPU) wordt de
> bottleneck. Opnieuw meten daar.

---

## F7 — `settle_ticks` is 3,4× gratis snelheid op t1

**2026-08-05** · `t1_gap`, 512 envs × 12 episodes, seed 0, random policy

| settle_ticks | ticks/episode | frac_nonzero | gem. items | env-steps/s |
|---|---|---|---|---|
| 600 (default) | 840 | 0,309 % | 0,082 | 660 |
| 300 | 540 | 0,309 % | 0,051 | 1117 |
| 150 | 390 | 0,309 % | 0,036 | 1712 |
| 100 | 340 | 0,309 % | 0,031 | 2029 |
| 60 | 300 | 0,309 % | 0,026 | **2275** |

**Betekenis:** `frac_nonzero` — de metriek die zegt of er überhaupt
leersignaal is — verandert **niet** tot settle 60. De keten van t1 is acht
tegels lang; die is ruim binnen 60 ticks doorgelopen en de rest is
wachttijd. 600 ticks is dus 3,4× rekenwerk zonder informatie.

Wat wél verandert is de **reward-schaal**: de gemiddelde opbrengst zakt van
0,082 naar 0,026. Ten opzichte van `first_item_bonus=5` wordt het
"werkende keten"-signaal daarmee relatief dominanter. Of dat het leren
helpt of schaadt is niet gemeten.

**Daarom is dit een experiment, geen instelling die we stil aanpassen.**
Eerste kandidaat-experiment van fase 1: t1 met settle 600 vs 100, drie
seeds, één variabele. Wint 100, dan itereert de rest van fase 1 ruim 3×
sneller.

---

## F8 — Native ARM64 levert weinig op; de env-loop is de bottleneck

**2026-08-05** · zelfde machine, twee omgevingen

De systeem-Python bleek een **x64-build onder Prism-emulatie**
(`platform.machine()` gaf `AMD64` op een ARM64-OS). Native ARM64-Python
geïnstalleerd en beide gemeten.

| | x64 onder emulatie | native ARM64 | verschil |
|---|---|---|---|
| | py 3.11.9, numpy 2.3.4 | py 3.12.10, numpy 2.5.1 | |
| **sim-doorvoer** (n=256) | 0,28 M ticks/s | 0,33 M ticks/s | **+18 %** |
| sim-doorvoer (n=4096) | 0,26 M ticks/s | 0,30 M ticks/s | +15 % |
| **env-loop t1** (n=512) | 519 steps/s | 619 steps/s | +19 % |
| env-loop t3 (n=512) | 1082 steps/s | 990 steps/s | **−9 %** |

**Betekenis — minder dan gehoopt, en dat is het interessante deel.** De
pure simulatie wordt ~15–18 % sneller, maar de volledige env-loop is per
saldo een wisselend beeld: t1 wint, t3 verliest zelfs licht. De rekentijd
zit dus niet alleen in de numpy-kernels van `sim.py`, maar voor een flink
deel in de laag eromheen — `observe()` bouwt elke stap een
`(N, 17, H, W)`-array op, en dat is Python- en geheugenwerk dat niet van
emulatie afhing.

Dat is een aanwijzing voor later: mocht doorvoer een knelpunt worden
(fase 4), dan is `observe()` een even serieuze kandidaat als `sim.py`.
Eerst meten waar de tijd zit, niet aannemen dat het de simulator is.

Kanttekening: dit is geen schoon experiment met één variabele — Python
3.11→3.12 en numpy 2.3.4→2.5.1 veranderden mee. Voor het doel (is native
de moeite waard? ja, marginaal) is dat voldoende.

**Gevolg:** `.venv-werk` op de laptop draait native ARM64. De cijfers in
F2, F6 en F7 blijven staan als de omgeving waarin ze gemeten zijn.

---

## F9 — De sim geijkt tegen Factorio 1.1: klok klopt al, twee bugs eruit

**2026-08-06** · nakijkronde met Koen, bronnen op de
[wiki](https://wiki.factorio.com/) · volledige afleiding in
[`SPELREGELS.md`](SPELREGELS.md) §10 en
[`FACTORIO-DATA.md`](FACTORIO-DATA.md)

### De verhoudingen (dit is wat telt, niet de absolute snelheden)

Alles genormaliseerd op één belt-tegel, want een uniforme tijdscompressie is
onschadelijk — dat is alleen een andere tickrate.

| Onderdeel | Echt | factosim v1 | Scheef | Nu |
|---|---|---|---|---|
| drill | 3,75 | 3,75 | **1,00×** | 30 ticks, ongewijzigd |
| belt | 1,00 | 1,00 | **1,00×** | 8 ticks, ongewijzigd |
| furnace | 6,00 | 4,00 | 1,50× te snel | 32 → **48** |
| inserter | 2,24 | 1,50 | 1,49× te snel | 12 → **18** |
| assembler | 1,88 | 3,75 | 2,0× te traag | 30 → **15** |

**factosim draait 4× sneller dan Factorio, uniform voor drill en belt.** Dat
was geen fout maar een keuze van tickrate, en de verhouding drill:belt bleek
al exact te kloppen: tussen twee erts op de belt liggen 3,75 tegels, in
beide. Alleen furnace, inserter en assembler stonden scheef.

### Belt: doorvoer klopt, capaciteit niet

| Yellow belt, één lane | Echt | factosim |
|---|---|---|
| Dichtheid | 4 items/tegel | 1 item/tegel |
| Snelheid | 1,875 tegels/s | 7,5 tegels/s |
| Drills per lane | **15** | **3,75** |

Dichtheid en snelheid heffen elkaar op in de dóórvoer, maar niet in de
**capaciteit**. Bij één drill is de belt voor 27 % bezet, dus in het huidige
curriculum bijt dit nergens; het bijt zodra de agent opschaalt. Dat is V3 en
het is geen constante die je kunt bijstellen — onze belt heeft geen lanes.

### Twee echte bugs

1. **Een inserter kon uit een drill pakken.** In Factorio kan dat niet: een
   drill duwt alleen op zijn eigen outputtegel. Gemeten gevolg vóór de fix:
   `drill → inserter → chest` gaf 27 erts in 840 ticks met **3 tegels**,
   evenveel als de 4-tegel-keten met belt. Er bestond dus een oplossing die
   het spel niet kent. Dit is de oorzaak van de t2-daling in F3.
2. **Bij samenvloeiende belts won de laagste index.** In het spel gaat de
   doorlopende belt voor en vult de invoeger alleen de gaten. Opgelost met
   een extra sorteersleutel, even vectorieel en even deterministisch.

### Wat de klok-correctie kost

| Variant | scripted t1 | scripted t3 | random t1 |
|---|---|---|---|
| v1 (f=32, i=12) | 26 erts | 36 plaat | 0,309 % |
| **v2 (f=48, i=18)** | **26 erts** | **24 plaat** | 0,391 % |
| alles 4× trager | 5 erts | 5 plaat | 0,309 % |

De middelste rij is wat er doorgevoerd is. t1 verandert niet (die is
drill-begrensd) en het leersignaal blijft. De onderste rij laat zien waarom
de klok níét vertraagd moet worden: dan blijft er van de absolute productie
vrijwel niets over.

**Betekenis.** Eén nakijkronde door iemand die het spel kent leverde twee
bugs, drie verkeerde constanten en drie ontbrekende mogelijkheden op — voor
de prijs van één sessie, tegen "erachter komen bij de blueprint-export in
fase 3". Zie [DEC-12](../.context/decisions.md).

---

## F10 — De illegale-zet-boete is verwaarloosbaar, maar dat is niet het probleem

**2026-08-06** · rekenwerk + meting op de startpositie van t1, formaat v1

| | Illegale zetten |
|---|---|
| Random speler | 20 % (1,19 van 6 beurten) |
| Agent die elke beurt dezelfde zet herhaalt | 83 % |
| Gemeten in de SC1-run (F5) | **26–66 %** |

Op stap 1 van t1 is 21 % van alle 3456 plaats-acties illegaal. Een random
speler betaalt over een hele episode 0,059 aan boetes, tegen ~31 beloning
bij succes — 0,2 %.

Maar de getrainde policy is **illegaler dan random**, en dat past niet bij
"de boete is te laag". Het past wel bij: de agent heeft de juiste zet
geleerd, doet hem in beurt 1, en herhaalt hem daarna vijf keer op een cel
die nu bezet is. De gemeten 26–66 % ligt precies tussen random en volledig
herhalen.

> **Bevestigd op 2026-08-06** met de gemigreerde SC1-checkpoint (F11). De
> greedy zettenreeks van seed 0 op t1 is: tweede drill, gat dichten, en dan
> **vier beurten dezelfde illegale zet**. De hypothese hieronder was juist.

**Gevolg:** `illegal_penalty` blijft op 0,05. Eerst de klaar-actie en het
beurtnummer (DEC-13), dan `illegal_rate` opnieuw meten, dan pas over de
boete beslissen. Een hogere boete nu zou de agent leren no-op'en in plaats
van herhalen — symptoombestrijding — en zou exploratie onderdrukken precies
waar die nodig is.

---

## F11 — De t1-policy heeft een coördinaat geleerd, geen concept

**2026-08-06** · `python scripts/q9_gap.py` · gemigreerde SC1-checkpoints
(seeds 0/1/2), greedy, 512 envs × 8 episodes, eval-seed 10 000, RTX 5080

Dezelfde task, alleen het gat verschuift over de belt. De policy heeft nooit
iets anders gezien dan x = 5.

| gat | policy (greedy) | scripted | random |
|---|---|---|---|
| (7,2) | 0,0000 ± 0,0000 | 1,000 | 0,56 % |
| (7,3) | 0,0000 ± 0,0000 | 1,000 | 0,39 % |
| (7,4) | 0,0000 ± 0,0000 | 1,000 | 0,63 % |
| **(7,5)** | **1,0000 ± 0,0000** | 1,000 | 0,46 % |
| (7,6) | 0,0000 ± 0,0000 | 1,000 | 0,61 % |
| (7,7) | 0,0000 ± 0,0000 | 1,000 | 1,12 % |

Niet "minder goed" maar **exact nul, op alle drie de seeds** — onder de
random vloer. Scripted haalt overal 1,000, dus elke gatpositie is even
oplosbaar en de meting zegt iets over de policy, niet over de task.

De gekozen zetten (`env.describe()`, seed 0, greedy) laten zien waarom:

| stap | gat op (7,5) | gat op (7,3) |
|---|---|---|
| 0 | drill (8,2) noord | drill (8,2) noord |
| 1 | **belt (7,5) oost** | drill (8,2) noord — illegaal |
| 2 | drill (0,0) — illegaal | drill (8,2) noord — illegaal |
| 3–5 | illegale herhalingen | **belt (7,5) oost** — illegaal |
| | **44 erts** | **0 erts** |

Hij legt zijn belt op (7,5) waar al een belt staat, en kijkt geen enkele
beurt naar (7,3). Er is geen zoekgedrag, alleen een gememoriseerde zet.

**Betekenis.** Dit was voorspeld in [`CURRICULUM.md`](CURRICULUM.md)
§Beperkingen en is nu gemeten in plaats van vermoed. Een gememoriseerde
coördinaat draagt nergens naartoe, dus dit is de meest waarschijnlijke
oorzaak als transfer naar t2 straks tegenvalt — en t2 heeft sinds F9 geen
eigen gradient meer, dus warm start is daar de enige route. Zie
[Q9](../.context/decisions.md).

**Wat dit resultaat niet zegt:** het meet een policy die getraind is op één
vaste wereld. Het zegt niets over of PPO het concept *kan* leren met
variatie in de task — dat is een aparte meting die een nieuwe run vraagt.

> **Meetopstelling.** De eerste versie van `q9_gap.py` gaf scripted 0,0000
> op álle posities: de `ScriptedAgent` kreeg een andere env-instantie dan
> `evaluate()` stapte, dus hij las een wereld die nooit bewoog. Zonder de
> plafondkolom was "policy nul" als resultaat gerapporteerd terwijl de
> opstelling stuk was. Vandaar dat scripted en random hier *per gatpositie*
> meelopen en niet uit F3 worden overgenomen.

---

## F12 — B.002 heeft een eigen gradient: het gat verplaatsen kost geen vloer

**2026-08-06** · 80 episodes × 512 envs = 40 960 potjes per regel, seed 0,
zelfde `evaluate()` voor alle vier de regels

| task | agent | `frac_nonzero` | gem. erts |
|---|---|---|---|
| B.001 | random | 0,486 % | 0,13 |
| B.001 | scripted | 1,000 | 26,00 |
| **B.002** | **random** | **0,520 %** | 0,14 |
| **B.002** | **scripted** | **1,000** | 26,00 |

**Betekenis.** Het gat per episode laten verspringen verandert de random
vloer niet — logisch, want een willekeurige speler plaatst overal even vaak,
dus of het gat nu vast op (7,5) zit of ergens tussen (7,2) en (7,7) maakt
voor zijn kans niets uit. Praktisch gevolg: **B.002 is zelfstandig leerbaar,
warm start van B.001 is geen voorwaarde.** Dat is niet vanzelfsprekend — bij
de oude t2 viel de vloer naar nul en werd transfer verplicht (F3, F9).

Het plafond staat op 1,000 zonder dat `ScriptedAgent` aangepast hoefde te
worden: die leest `sim.ent` en plaatst de eerste cel die niet klopt, dus hij
vindt het gat waar het ook ligt.

### De vloer is minder precies dan we hem opschreven

Dezelfde vloer voor B.001 is nu drie keer gemeten, met drie uitkomsten:

| bron | potjes | uitkomst |
|---|---|---|
| F3 | 40 960 | 0,540 % |
| F12 (hierboven) | 40 960 | 0,486 % |
| `scripts/baselines.py` | 6 144 | 0,391 % |

Alle drie liggen binnen ongeveer twee standaardafwijkingen van elkaar — bij
0,45 % en 40 960 potjes zijn dat ~185 treffers met een spreiding van ±0,033
procentpunt, en bij 6 144 potjes ±0,085. Het is dus **ruis, geen regressie**,
maar het betekent wel dat de vloer met drie cijfers opschrijven schijnnauw&shy;
keurigheid is.

**Zo gebruiken we hem voortaan:** de random vloer op B.001/B.002 is
**~0,4–0,55 %**. Een trainingsresultaat is pas een resultaat als het daar
ondubbelzinnig boven ligt; voor de nauwkeurigheid die we nodig hebben (is het
0,5 % of is het 1,000?) is dat ruim genoeg. Wie een preciezere vloer wil,
moet potjes bijzetten, niet het getal overschrijven.

### Wat dit resultaat niet zegt

Dat B.002 een vloer heeft, betekent niet dat PPO hem haalt. Random scoort
door blind te plaatsen; leren vraagt dat de policy het gat in de observatie
*ziet*. F11 laat zien dat de B.001-policy dat niet doet. Dit is de meting die
zegt dat de task eerlijk is, niet dat hij lukt.

---

## F13 — De random vloer valt van een klif zodra er méér dan één zet nodig is

**2026-08-06** · 40 episodes × 512 envs = 20 480 potjes per regel, seed 0,
zelfde `evaluate()` voor vloer en plafond

| task | zetten | beurten | scripted | erts | random |
|---|---|---|---|---|---|
| B.001 | 1 | 6 | 1,000 | 26,0 | 0,454 % |
| B.002 | 1 | 6 | 1,000 | 26,0 | 0,488 % |
| B.003 | 1 | 6 | 1,000 | 25,4 | 0,557 % |
| **B.004** | **6** | 12 | 1,000 | 34,0 | **0 van 20 480** |
| **B.005** | **6–14** | 24 | 1,000 | 49,3 | **0 van 20 480** |
| B.006 | 1 | 6 | 1,000 | 26,0 | 0,259 % |
| B.007 | 1 | 6 | 1,000 | 25,4 | 0,278 % |
| B.008 | 1 | 6 | 1,000 | 25,6 | 0,552 % |
| B.009 | 1 | 6 | 1,000 | 25,4 | 0,518 % |
| B.010 | 1 | 6 | 1,000 | 26,0 | 0,234 % |
| B.011 | 1 | 6 | 1,000 | 25,4 | 0,273 % |
| **B.012** | **2** | 8 | 1,000 | 29,0 | **0 van 20 480** |
| **B.013** | **2** | 8 | 1,000 | 28,2 | **0,010 %** (2 van 20 480) |

**Betekenis — dit bepaalt de volgorde van het hele curriculum.** Bij één
juiste zet zit de vloer tussen 0,23 en 0,56 %; bij twee zetten is hij al nul
of vrijwel nul. Dat is geen geleidelijke afname maar een klif, en de oorzaak
is meetkundig: de kans om per ongeluk te scoren is ruwweg de kans per zet tot
de macht van het aantal zetten, en die kans is ~1/2162 per beurt.

Gevolg: **negen van de dertien tasks zijn zelfstandig leerbaar, vier niet.**
B.004, B.005, B.012 en B.013 hebben een gradient van exact nul — daar doet
geen enkele hyperparameter, learning rate of looptijd iets. Warm start is
daar geen versnelling maar de enige route (vergelijk DEC-01, vervallen, en
DEC-15).

Praktisch: de negen één-zet-tasks hebben elkaar niet nodig en kunnen in
willekeurige volgorde. De vier andere hangen volledig aan transfer — en dat
is nog nooit gemeten (SC2). Werkt het niet, dan is een derde van de ladder
onbereikbaar, en dat weet je na één experiment in plaats van na dertien.

Het plafond staat overal op 1,000 zonder dat `ScriptedAgent` per task
aangepast hoefde te worden: die volgt het doelplan dat de task zelf
achterlaat, dus er is geen tweede kopie van de layout die kan afwijken.

### De plafondkolom ving een fout die verder onzichtbaar was

Deze meting is twee keer gedraaid. De eerste keer gaf hij dit:

| task | scripted (1e run) | scripted (2e run) | wat varieert |
|---|---|---|---|
| B.001, B.002 | 1,000 | 1,000 | niets · plek |
| **B.003** | **0,027** | **1,000** | opzet + plek |
| B.004 | 1,000 | 1,000 | niets |
| **B.005** | **0,221** | **1,000** | opzet + plek |
| **B.008** | **0,224** | **1,000** | opzet + plek |

Exact de tasks met een variabele opzet stonden op een vals plafond, en exact
de tasks met een vaste opzet niet. Oorzaak: `ScriptedAgent` bepaalde bij
zijn constructie of een task een doelplan-per-wereld heeft, maar dat plan
ontstaat pas bij `reset()` — dus viel hij terug op het oude hardgecodeerde
plan, dat bij een vaste opzet toevallig nog klopte. Gedrag dat afhing van de
aanroepvolgorde; nu een expliciete vlag op de env.

**Zonder de plafondkolom was dit niet opgevallen**: de vloer was normaal, de
tests slaagden (die resetten toevallig eerst), en een lage score was
verklaard als "die task is nu eenmaal moeilijk". Dat is de tweede keer
diezelfde dag dat het plafond een kapotte meetopstelling ving — zie ook F11.

---

## F14 — We gebruiken 0,8 van 20 cores, en de GPU staat stil bij elke meting

**2026-08-06** · Intel Core Ultra 7 265KF (20 cores / 20 threads), RTX 5080,
numpy 2.5.1, torch 2.13.0+cu130

### Wat een commando kost

| Commando | Wat het doet | Wandtijd |
|---|---|---|
| `scripts/demo.py` | sanity check | 0,2 s |
| `scripts/trace_episode.py` | één episode van één task | 0,2 s |
| `scripts/traces_ladder.py` | 13 tasks × 3 seeds + index | 2,2 s |
| `python -m pytest` | 154 invarianten | 10,5 s |
| `scripts/baselines.py` | 13 tasks, 12 episodes random | 4,6 min |
| laddermeting (F13) | 13 tasks × 40 episodes × vloer + plafond | **28,6 min** |
| `train.py --seeds 0 1 2 --total-steps 500000` | drie seeds PPO | **~17 min** (afgeleid uit 1 677 steps/s) |

De praktische regel die eruit volgt: **alles wat de sim veel episodes laat
draaien kost minuten, al het andere kost seconden.** Traces en tests zijn
gratis; een baseline over de hele ladder niet.

### Waar de tijd zit — en waar hij níét zit

| | doorvoer | cores in gebruik |
|---|---|---|
| `sim.step`, n=512 | 0,65 M tick/s | **0,7 van 20** |
| `sim.step`, n=4096 | 0,49 M tick/s | 0,8 van 20 |
| volledige env-loop, n=512 | 0,26 M tick/s | 0,8 van 20 |
| PPO-training | 1 677 env-steps/s | 0,8 + GPU |

Gemeten als `process_time / perf_counter`, dus het effectieve aantal
gebruikte cores over alle threads.

**Dit is geen bug maar de verwachte uitkomst**, en het verklaart waarom de
taakbeheerder ~4 % CPU en 0 % GPU laat zien:

1. **numpy is hier single-threaded.** De sim doet integer-indexing, boolean
   maskers en scatter-writes. Multithreading in numpy komt van BLAS, en BLAS
   raakt alleen matrixvermenigvuldigingen — die zitten hier niet in. De
   vectorisatie van dit project gaat over de **N-dimensie**, niet over cores.
2. **De GPU doet bij een baseline niets**, want er is geen netwerk: random en
   scripted zijn pure numpy. Tijdens training doet hij wel werk, maar de
   simulatie blijft op de CPU en is dan de bottleneck — precies wat
   [DEC-05](../.context/decisions.md) voorspelde.

### Wat het goedkoopst sneller maakt

Op volgorde van opbrengst per uur werk, geen van alle uitgevoerd:

1. **Tasks parallel in aparte processen.** 19 cores staan stil; 13 tasks
   tegelijk maakt de laddermeting ~10× korter (28,6 min → ~3 min). Raakt
   `sim.py` niet en verandert geen enkel resultaat — het is dezelfde meting,
   alleen naast elkaar. Grootste win, kleinste risico.
2. **`settle_ticks` 600 → 100.** F7 meet 3,4× sneller met een identiek
   leersignaal. Staat al als experiment op de todo; let op dat de
   reward-schaal wel verandert.
3. **Minder episodes per meting.** Lineair, maar het kost precisie in de
   vloer — en F12 laat zien dat die al aan de ruizige kant is.
4. **numba of Rust.** Zou de 0,26 M tick/s aanpakken, maar
   [DEC-03](../.context/decisions.md)/DEC-08 stellen dat uit tot de logica
   vaststaat. Nu herschrijven betekent elke simwijziging twee keer doen.

**Niet doen: `n_envs` verhogen om "meer te benutten".** F2 laat zien dat de
doorvoer vlak is van 256 tot 4096 envs, en hierboven is n=4096 zelfs langzamer
per tick dan n=512. Meer werelden geeft meer potjes per meting, geen hogere
snelheid.

### Bijvangst: 500k env-steps is overkill voor de één-zet-tasks

De timingrun deed 60k env-steps op B.001 en kwam op `frac_nonzero` 0,996
(sampled) / 1,000 (greedy). Dat past bij F5.1 — leermoment rond 9k, convergentie
rond 50k. Voor tasks met één juiste zet is **~100k env-steps** waarschijnlijk
genoeg; 500k reserveren voor de tasks die transfer nodig hebben. Dat scheelt
een factor 5 in elke vergelijking. Aanname, niet gemeten over meerdere seeds.

---

## F15 — Entiteiten met echte groottes: de ladder blijft staan

**2026-08-07** · `python scripts/baselines.py` · 512 envs x 12 episodes,
seed 0, formaat v3 (multi-tile)

Na de multi-tile-wijziging (DEC-17): drill 3x3, furnace 2x2, assembler 3x3, de rest 1x1. Alle
eerdere floors zijn daarmee vervallen; dit zijn de nieuwe.

| Task | Budget | Floor | Was (1x1) |
|---|---|---|---|
| B.001 | 6 | 0,472 % | 0,472 % |
| B.002 | 6 | 0,570 % | 0,456 % |
| B.003 | 6 | 0,472 % | 0,570 % |
| B.004 | 12 | **0 %** | 0 % |
| B.005 | 24 | **0 %** | 0 % |
| B.006 | 6 | 0,342 % | 0,260 % |
| B.007 | 6 | 0,244 % | 0,277 % |
| B.008 | 6 | **0,732 %** | 0,521 % |
| B.009 | 6 | 0,553 % | 0,505 % |
| B.010 | 6 | 0,244 % | 0,309 % |
| B.011 | 6 | 0,212 % | 0,244 % |
| B.012 | 8 | 0,033 % | 0,016 % |
| B.013 | 8 | **0 %** | 0 % |

**Betekenis.** De klif uit F13 blijft staan: vier tasks hebben een floor van
exact nul en zijn zonder warm start onleerbaar. De overige schuiven wat heen
en weer binnen de ruis.

> **Vervangen door [F18](#f18--het-palette-tilt-de-vloer-op-maar-redt-de-nul-tasks-niet)
> als vergelijkingspunt.** Deze floors zijn gemeten over de volle
> actieruimte; sinds 2026-08-07 trekt random binnen het palette van de task.
> De cijfers hier blijven geldig als "vloer zonder palette" en zijn te
> reproduceren met `--palette off`.

**Onverklaard:** B.008 ging omhoog van 0,52 % naar 0,73 %. Een 3x3-drill
heeft 12 legale ankerposities op het 2x2-ertsveld; het vermoeden is dat meer
daarvan toevallig een werkende uitvoertegel opleveren dan bij 1x1. Niet
uitgezocht -- dat hoort bij thema C voordat dit als baseline gebruikt wordt.

**Meetopzet gewijzigd.** Elke task krijgt sinds vandaag een eigen
random-stroom (`SeedSequence.spawn`), vastgepind op zijn positie in de
ladder. Daarvoor deelden alle tasks er één en hing het resultaat af van de
volgorde waarin gemeten werd. Serieel en parallel geven nu identieke cijfers;
gecontroleerd.

---

## F16 — Parallelisme: 5,8x op de laddermeting

**2026-08-07** · `python scripts/baselines.py [--jobs 1]` · laptop, ARM64,
12 cores, 13 tasks x 6144 potjes

| | Wandtijd |
|---|---|
| Serieel (1 proces) | 501,9 s |
| Parallel (12 processen) | **87,3 s** |

**5,8x**, met identieke cijfers. Niet 12x omdat de wandtijd nu bepaald wordt
door de traagste task alleen: B.005 heeft 24 bouwbeurten en loopt het
langst door. Meer cores helpen daar niet meer aan -- de winst zit in het
aantal tasks, niet in het aantal cores.

---

## F17 — Smoke run op de nieuwe wereld: B.001 wordt opgelost, maar gememoriseerd

**2026-08-07** · `python scripts/train.py --smoke --task B.001` · 1 seed,
50k env-steps, 256 envs, CPU (ARM64-laptop) · commit `141434a+dirty`

> Smoke run: **één seed, geen leerclaim.** Wat hieronder staat is een
> waarneming over deze ene run, geen resultaat over de task.

`frac_nonzero` 0,996, tegen een floor van 0,0044 en een plafond van 1,000.
Leermoment rond 8k env-steps. Entropy zakt van 7,66 (= ln 2162, dus de
actieruimte klopt) naar 2,93.

### F17.1 — De policy lost B.001 op met een inserter, niet met een belt

Zet in beurt 1 een **inserter op (7,5)** neer. Die pakt van de belt op (7,4)
en zet neer op (7,6): hij overbrugt het gat in plaats van het te dichten.
Levert 27 erts, tegen 26 van de scripted agent.

Net als bij F5.2 is `ScriptedAgent` dus niet de enige oplossing. En het
betekent dat B.001 niet leert wat we dachten dat hij leerde -- de aanleiding
voor het palette-voorstel in `.context/todo.md` §PRIORITEIT 0.

### F17.2 — Op B.002 is het puur geheugen

Dezelfde policy losgelaten op B.002, waar het gat per wereld verspringt:

| | |
|---|---|
| Gescoord | **84 van 512 = 16,4 %** |
| Verwacht bij altijd één vaste plek spelen | 20,0 % (het gat komt uit 5 posities) |

In een mislukte wereld (gat op (7,8)) speelt hij zes beurten lang dezelfde
zet -- inserter op (7,5) -- die vijf keer geweigerd wordt.

Dat is **F11 gereproduceerd op de nieuwe wereld**, nu met het mechanisme
zichtbaar in plaats van alleen het getal.

### F17.3 — De illegal_rate-hypothese uit F10 is bevestigd

`illegal_rate` klimt naar 0,58. F10 opperde dat dit geen te lage boete is
maar een agent die zijn ene zet herhaalt; de trace laat precies dat zien.
De klaar-actie bestaat sinds vandaag, maar in 50k stappen heeft hij niet
geleerd hem te gebruiken.

`explained_var` zakt naar -20 a -45 en herstelt niet binnen 50k. Bij F5.3 was
dat een transient die over 500k wel herstelde; hier onbekend.

---

## F18 — Het palette tilt de vloer op, maar redt de nul-tasks niet

**2026-08-07** · `python scripts/baselines.py --palette both --episodes 40` ·
512 envs × 40 episodes = **20 480 potjes per cel**, seed 0, trainings-PC
(x64, 13 processen, 404 s)

Elke task deelt sinds vandaag alleen de entiteitstypes uit die hij zelf
weglaat (`CURRICULUM.md` §Het palette). Beide kolommen komen uit dezelfde
random-stroom per task, dus het verschil komt van het palette en niet van een
andere trekking.

| Task | Bouwacties | Vloer zonder palette | Vloer met palette | Factor |
|---|---|---|---|---|
| B.001 | 2160 → 576 | 0,459 % | 0,854 % | 1,9× |
| B.002 | 2160 → 576 | 0,547 % | 1,553 % | 2,8× |
| B.003 | 2160 → 576 | 0,449 % | 1,226 % | 2,7× |
| **B.004** | 2160 → 576 | **0 %** | **0 %** | — |
| **B.005** | 2160 → 576 | **0 %** | **0 %** | — |
| B.006 | 2160 → 576 | 0,283 % | 0,938 % | 3,3× |
| B.007 | 2160 → 576 | 0,259 % | 0,791 % | 3,1× |
| B.008 | 2160 → 576 | 0,581 % | 1,963 % | 3,4× |
| B.009 | 2160 → 576 | 0,508 % | 1,802 % | 3,5× |
| **B.010** | 2160 → **144** | 0,288 % | **3,696 %** | **12,8×** |
| **B.011** | 2160 → **144** | 0,249 % | **3,657 %** | **14,7×** |
| B.012 | 2160 → 1152 | 0,020 % (4) | 0,005 % (1) | ruis |
| B.013 | 2160 → 1152 | 0,005 % (1) | 0,010 % (2) | ruis |

**Betekenis — de klif van F13 staat er nog.** Alle negen één-zet-tasks gaan
omhoog, factor 1,9 tot 14,7. De vier meerzet-tasks bewegen niet: B.004 en
B.005 blijven exact nul, B.012 en B.013 blijven op 1 à 4 treffers van 20 480
en dat is niet van nul te onderscheiden. **Warm start blijft dus de enige
route naar die vier** — het palette is een hulpmiddel voor de tasks die al
leerbaar waren, geen oplossing voor de tasks die het niet waren. Precies wat
het voorstel in `todo.md` voorspelde.

**De winst is niet evenredig met de krimp.** B.001 krimpt 3,75× (2160 → 576)
maar zijn vloer stijgt maar 1,9×, terwijl B.006 en B.008 bij dezelfde krimp
wél ~3,4× halen. Hypothese, niet gemeten: zonder palette had B.001 een tweede
scorende zet — de inserter-brug van [F17.1](#f17--smoke-run-op-de-nieuwe-wereld-b001-wordt-opgelost-maar-gememoriseerd).
Die valt met het palette weg, dus de teller krimpt mee. Te toetsen door de
ongemaskeerde vloer op te splitsen naar het type dat scoorde.

**B.010/B.011 springen eruit** omdat een kist ongericht is: 144 acties in
plaats van 576. Dat is geen eigenschap van de task maar van het formaat
(v2, richting weg bij ongerichte types).

**Reproduceerbaarheid.** De kolom zonder palette reproduceert F15 binnen de
ruis (B.001 0,459 % vs 0,472 %; F13 mat 0,454 %). `random_actions()` trekt
zonder palette bit-identiek dezelfde stroom als vóór vandaag — vastgelegd in
`tests/test_palette.py::test_random_zonder_palette_is_bit_identiek_aan_de_oude_vloer`.

### F18.1 — Met het palette legt de policy een belt, geen inserter

**2026-08-07** · `python scripts/train.py --smoke --task B.001` (1 seed, 50k
env-steps, RTX 5080) + `scripts/trace_episode.py` op dat checkpoint

> Smoke run: **één seed, geen leerclaim.**

`frac_nonzero` 0,998 gesampeld, 1,000 greedy, tegen een gemaskeerde vloer van
0,98 %. De trace laat zien wat er nu gebouwd wordt: **belt op (7,5) richting
oost**, 26 erts — de zet die de task bedoelde, en gelijk aan de scripted
referentie. Zonder palette was dat een inserter met 27 erts (F17.1).

Entropie zakt van ~6,3 (= ln 578, dus het masker doet wat het moet) naar 2,9.

**Wat het palette níét oplost:** `illegal_rate` blijft 0,34–0,43. De policy
herhaalt zijn ene zet zodra de belt ligt, in plaats van `klaar` te zeggen —
F17.3 ongewijzigd. Dat is een reward-vraagstuk, geen actieruimte-vraagstuk.

---

## Meetregels

- Elke meting hier is reproduceerbaar met het commando dat erbij staat.
- Seed altijd vermelden. Hardware vermelden bij performance-metingen.
- Een meting die niet reproduceert wordt niet stilletjes overschreven —
  je zet de nieuwe eronder met datum en hardware, en noteert het verschil.
- Negatieve resultaten horen hier net zo goed thuis als positieve.

---

*Last Updated: 2026-08-07*
