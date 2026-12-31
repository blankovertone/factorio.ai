# Meetresultaten

**Bron voor:** alle getallen over doorvoer, baselines en trainingsresultaten.
Andere documenten verwijzen hiernaar en kopiëren geen cijfers.

Format per meting: wat, hoe gemeten, uitkomst, wat het betekent.

> **⚠️ Taaknamen B.004 t/m B.013.** Die tasks bestaan sinds 2026-08-08 niet
> meer (DEC-22): ze waren gebouwd vóór er één van getraind was, en zijn
> weggehaald omdat de ladder taak voor taak groeit. De metingen hieronder
> blijven geldig over de wereld zoals die toen was — maar **`B.004` verwijst
> nu naar een andere task** (belt-of-inserter, het oude B.014). Waar F13, F15,
> F18 en F21 het over B.004 t/m B.013 hebben, gaat het over de verdwenen
> tasks. Alleen B.001, B.002 en B.003 betekenen overal hetzelfde.
>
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

## F19 — SC1 gehaald op v3: B.001 met palette, 3 seeds

**2026-08-07** · `python scripts/train.py --task B.001 --seeds 0 1 2
--total-steps 200000` · 512 envs, RTX 5080 ·
`experiments/runs/2026-08-07-B.001-v3-palette/`

| | |
|---|---|
| `frac_nonzero` (greedy, 3 seeds) | **1,0000 ± 0,0000** |
| Random vloer (binnen het palette) | 0,0103 |
| Scripted plafond | 1,0000 |
| Leermoment | ~30k env-steps |
| Convergentie | ~60k env-steps |

**Betekenis.** SC1 staat weer, nu op de multi-tile-wereld en mét palette. Het
oude SC1-cijfer (F5.1) was op v2 gemeten en telde niet meer als
vergelijkingspunt.

**F14 bevestigd:** ~100k env-steps is genoeg voor een één-zet-task. Alle drie
de seeds zitten vóór 100k op 1,000; de resterende 100k verandert niets. De
500k uit de eerdere runs was een factor 5 te ruim.

**`illegal_rate` blijft 0,21–0,27** en zakt niet. Ongewijzigd beeld sinds F10:
de policy herhaalt zijn zet nadat de belt ligt in plaats van `klaar` te
zeggen. Onschadelijk hier, want de reward-aftrek weegt niet op tegen 26 erts,
maar het is geen gedrag dat je meeneemt naar een task met een krap budget.

**Wat dit níét zegt.** B.001 heeft **één** wereld (F20). Dit cijfer bewijst
dat de leerlus werkt op de nieuwe wereld — niet dat er iets generaliseerbaars
geleerd is. Dat was al bekend uit F11 en is precies waarom B.002 bestaat.

---

## F20 — De wereldruimte van de ladder is klein en volledig telbaar

**2026-08-07** · 2048 envs × 12 resets = 24 576 trekkingen per task,
vingerafdruk over `ent` + `dirn` + `ore`. In de laatste ronde kwam er bij
**geen enkele task** nog een nieuwe wereld bij: dit zijn geen schattingen maar
de volledige ruimte.

| Werelden | Tasks | Juiste zetten |
|---|---|---|
| **1** | B.001, B.004, B.006, B.010 | 1 · 5 · 1 · 1 |
| **5** | B.002, B.012 | 1 · 2 |
| **9** | B.008 | 1 |
| **81** | B.005, B.007, B.009, B.011 | 5–13 · 1 · 1 · 1 |
| **645** | B.003, B.013 | 1 · 2 |

**De oorzaak is één ontwerpkeuze: de kolommen liggen vast.** Het ertsveld
staat altijd op kolom 1, de kist altijd op kolom 10; alleen de rijen variëren
(`RIJEN_VARIABEL`, 9 waarden). Daarmee is 9 × 9 = 81 de bovengrens voor elke
task die "variabele opzet" heet, en 645 voor de twee die daarbovenop ook nog
een wisselende ontbrekende belt hebben.

**Betekenis.** Een netwerk met 19,96 M parameters (F19-checkpoint) kan 81
werelden uit het hoofd leren. "Variabele opzet" toont dus niet aan dat een
policy zoekt — het toont hoogstens aan dat hij 81 antwoorden kan onthouden.
Dat is dezelfde val als F11, één niveau hoger.

**Vier tasks hebben letterlijk één wereld.** Daar meten drie seeds alleen de
netwerkinitialisatie. B.004, B.006 en B.010 zijn daarom uit de ladder gehaald
(DEC-19); B.001 blijft, want dat is bewust de instap — de enige plek waar de
random vloer signaal geeft.

---

## F21 — Kolommen los: 28× meer werelden, en de vloer blijft staan

**2026-08-07** · `python scripts/baselines.py --episodes 40` · 512 envs × 40
episodes = 20 480 potjes per regel, seed 0 · na [DEC-20](../.context/decisions.md)

Ertsveld en kist verspringen sinds nu ook in **kolom**, niet alleen in rij.
Wereldruimte per task, exact geteld met de methode van F20:

| Task | Werelden vóór | Werelden na | Vloer vóór (F18) | Vloer na |
|---|---|---|---|---|
| B.003 | 645 | **10 603+** | 1,226 % | **1,621 %** |
| **B.005** | 81 | **2 268** | **0 %** | **0,415 %** |
| B.007 | 81 | 2 268 | 0,791 % | 0,815 % |
| B.008 | 9 | 54 | 1,963 % | 2,007 % |
| B.009 | 81 | 2 268 | 1,802 % | 1,748 % |
| B.011 | 81 | 2 268 | 3,657 % | 3,867 % |
| B.013 | 645 | 10 603+ | 0,010 % (2) | 0,015 % (3) |
| B.001 · B.002 · B.012 | 1 · 5 · 5 | ongewijzigd | — | identiek aan F18 |

**Betekenis 1 — variatie kost geen leerbaarheid.** B.007, B.008, B.009 en
B.011 hebben 28× zoveel werelden en een vloer die binnen de ruis gelijk
blijft. Dat is geen toeval maar meetkunde: de vloer is de kans dat random in
zes beurten de juiste cel én richting raakt, en dat is per wereld 1 op 576
ongeacht hoevéél werelden er bestaan. Memoriseren wordt dus onmogelijk zonder
dat starten moeilijker wordt.

**Betekenis 2 — B.005 is losgekomen van exact nul.** Met vaste kolommen was de
keten altijd even lang: erts op 1, kist op 10, dus vijf belttegels. Nu kan de
kist op `kol_erts + 5` staan en is er **één** belttegel nodig. B.005 vraagt
alle belts, dus dat is het verschil tussen kansloos en 0,415 %. **Eén task
minder die van warm start afhangt**; binnen de ladder blijven alleen B.012
(1 van 20 480) en B.013 (3 van 20 480) praktisch nul.

**Onverklaard:** B.003 ging van 1,226 % naar 1,621 %, terwijl het aantal
juiste zetten (één) niet veranderde. Hypothese, niet gemeten: bij een korte
keten heeft het erts minder tegels te reizen en haalt het vaker de kist
binnen de episode. Te toetsen door de vloer uit te splitsen naar ketenlengte.
Zelfde richting als de B.008-sprong die sinds F15 open staat.

---

## F22 — B.002 warm gestart: 0,67, en het is een lookup-tabel

**2026-08-07** · `python scripts/train.py --task B.002 --seeds 0 1 2
--total-steps 300000 --init <B.001-runmap>` ·
`experiments/runs/2026-08-07-B.002-warm/`

| | |
|---|---|
| `frac_nonzero` (3 seeds) | **0,6699 ± 0,0923** |
| Random vloer | 0,0137 |
| Scripted plafond | 1,0000 |
| Hypothese vooraf | ≥ 0,95 — **verworpen** |

**De warm start draagt over.** Bij de eerste iteratie staat `frac_nonzero` al
op 0,17–0,21, precies de 16,4 % die F17.2 mat voor de ongetrainde overdracht.
De B.001-policy begint dus niet van nul.

### Uitgesplitst per gatpositie

B.002 trekt het gat uit vijf posities. Score per positie, greedy, 512 envs ×
8 episodes:

| Gat op x | seed 0 | seed 1 | seed 2 |
|---|---|---|---|
| 4 | **0,000** | 1,000 | 1,000 |
| 5 | 1,000 | 1,000 | 1,000 |
| 6 | 1,000 | **0,000** | **0,000** |
| 7 | **0,000** | **0,000** | 1,000 |
| 8 | 1,000 | 1,000 | 1,000 |
| | 3 van 5 | 3 van 5 | 4 van 5 |

Die 3/5, 3/5 en 4/5 zijn exact de 0,611 / 0,598 / 0,800 uit de trainingsrun —
twee onafhankelijke metingen die hetzelfde zeggen.

**Betekenis. De policy zoekt niet; hij kent antwoorden.** Waar hij een positie
niet geleerd heeft, scoort hij 0,000 — onder de random vloer, dus hij plaatst
consequent fout in plaats van te gokken. x = 5 lukt bij alle drie: dat is de
positie waarop B.001 getraind is, en die overleeft de overdracht.

> Bij greedy evaluatie op één vaste gatpositie zijn alle 512 werelden
> identiek, dus 0,000 of 1,000 is deels een artefact van die opzet. De
> overeenkomst met de trainingsscores — die wél over gemengde werelden lopen —
> is het eigenlijke bewijs.

> ⚠️ **De conclusie die hier stond — "dit is geen hyperparameter-probleem,
> het is de architectuur" — is door [F24](#f24--hetzelfde-met-1m-steps-twee-van-de-drie-seeds-halen-het-plafond)
> weerlegd.** Met 1M steps in plaats van 300k halen twee van de drie seeds
> alsnog alle vijf posities. Het conclusiegedeelte blijft hier staan omdat de
> redenering zelf klopt (een FC-head deelt niets tussen posities) — alleen
> het gevolg dat ik eraan verbond niet: hij is inefficiënt, niet onmachtig.

De actor-head is één FC-laag van 9216 → 2162 en leert per positie een apart
pad; niets in de architectuur deelt "een gat op x hoort bij de actie op x"
over posities heen. Dat maakt de **gefactoriseerde of volledig
convolutionele head** uit [`ARCHITECTURE.md`](ARCHITECTURE.md) §Actie
aantrekkelijk — maar als efficiëntiewinst, niet als voorwaarde.

**Bijvangst:** `illegal_rate` klimt tijdens deze run naar 0,54–0,71, hoger dan
in elke eerdere run. Past bij het beeld: op een positie die hij niet kent,
herhaalt hij een zet die geweigerd wordt.

---

## F23 — B.014: wat werkt waar, en de vloer per gatsoort

**2026-08-07** · handmatig gebouwde L-keten, 1200 ticks, elk van de drie
posities × 8 mogelijkheden (belt en inserter × 4 richtingen)

Koens ontwerpvraag: snapt de agent het verschil tussen een belt en een
inserter? Dat is alleen te meten als beide stukken **soms wel en soms niet**
werken. Wat waar werkt:

| Ontbrekende positie | beste belt | beste inserter |
|---|---|---|
| recht stuk op de belt | 38 erts (oost) | 38 erts (oost) |
| **de bocht** | 38 erts (oost) | **0 — werkt niet** |
| **naast de kist** | **0 — werkt niet** | 38 erts (oost) |

Een inserter verplaatst 180° — oost↔west of noord↔zuid — van belt naar belt
of van belt naar kist. Hij kan geen hoek om; een belt kan geen kist vullen.
In de bocht is er dus precies **één** goed antwoord uit acht, op een recht
stuk zijn er **twee**.

**Vastgelegd in `tests/test_env.py`.** Verandert dit ooit stilletjes, dan is
B.014 zinloos in plaats van moeilijk — en dat merk je anders pas na een
trainingsrun.

### Vloer en plafond per gatsoort

`python scripts/b014_per_soort.py` · 512 envs × 8 episodes, seed 10 000

| | recht stuk | de bocht | naast de kist |
|---|---|---|---|
| random (vloer) | **0,012** | 0,005 | 0,006 |
| scripted (plafond) | 1,000 | 1,000 | 1,000 |

Over alle soorten samen is de vloer 0,835 % (`baselines.py --episodes 40`,
20 480 potjes) — ruim boven nul, dus B.014 is zelfstandig leerbaar en heeft
geen warm start nodig.

**Het rechte stuk is twee keer zo makkelijk voor random** als de andere twee,
precies omdat er twee goede antwoorden zijn. Wie B.014 met één getal
samenvat, verbergt dat — en verbergt daarmee ook een policy die overal
hetzelfde stuk neerlegt. Daarom splitst `b014_per_soort.py` uit.

---

## F24 — Hetzelfde met 1M steps: twee van de drie seeds halen het plafond

**2026-08-07** · zelfde run als F22, alleen `--total-steps 1000000` in plaats
van `300000`. Eén variabele · `experiments/runs/2026-08-07-B.002-warm-1M/`

| Seed | 300k (F22) | 1M | posities gekend |
|---|---|---|---|
| 0 | 0,611 | **1,000** | 5 van 5 |
| 1 | 0,598 | **1,000** | 5 van 5 |
| 2 | 0,800 | 0,801 | 4 van 5 (mist x = 6) |
| **gemiddeld** | 0,670 ± 0,092 | **0,930 ± 0,091** | |

**Betekenis. De conclusie van F22 was voorbarig.** De FC-head kán het leren;
hij had meer budget nodig. Wat er bij 300k als een architectuurgrens uitzag,
was een run die te vroeg werd afgekapt.

**Het is niet alleen looptijd.** Kijk naar het verloop van seed 0:

| iteratie | steps | `frac_nonzero` | entropie | `illegal_rate` |
|---|---|---|---|---|
| 50 | 154k | 0,629 | **0,75** | **0,854** |
| 100 | 307k | 0,998 | 1,84 | 0,647 |
| 200 | 614k | 1,000 | 3,67 | 0,081 |
| 300 | 922k | 1,000 | 3,93 | **0,036** |

Rond 150k klapt de entropie bijna dicht (0,75) en piekt `illegal_rate` op
0,85: de policy zit vast in een lokaal optimum en herhaalt één zet. Daarna
klimt hij eruit — de entropie loopt terug op naar 3,9 en de illegale zetten
zakken naar 0,036. **`anneal_lr` schaalt op `total_steps`**, dus bij een
budget van 300k was de learning rate al bijna nul op het moment dat hij in
dat dal zat. Meer steps gaf hem niet alleen tijd maar ook de leersnelheid om
eruit te komen.

**`illegal_rate` is voor het eerst opgelost.** 0,036 aan het eind, tegen
0,21–0,27 in F19 en 0,54–0,71 in F22. De klaar-actie wordt dus wél geleerd —
met genoeg budget. Dat sluit F10, F17.3 en F18.1 af: het was geen te lage
boete en geen ontbrekende actie, maar te weinig tijd.

**Wat het níét zegt.** B.002 heeft vijf werelden; vijf antwoorden leren is
nog steeds geen zoekgedrag. De open vraag verschuift naar B.003 met zijn
10 603 werelden — daar kan geen tabel meer in. Dát is de test, en die staat
klaar.

**Praktisch gevolg voor elke volgende run:** 300k is te krap voor een task
met variatie. F14's "~100k is genoeg" gold voor B.001 met één wereld en
generaliseert niet.

---

## F25 — E.002: een bonus op een onbereikbare actie leert niets

**2026-08-07** · `train.py --task B.002 --klaar-bonus 3.0 --init <B.001>` ·
1M steps, 3 seeds, warm gestart · afgebroken na seed 2 · negatief resultaat

`klaar_rate` bleef **exact 0,0000** over alle seeds en alle 325 iteraties. De
bonus is geen enkele keer uitbetaald.

**De oorzaak is niet de hoogte van de bonus maar de bereikbaarheid van de
actie.** Kans die de policy aan `KLAAR` geeft, gemeten op de eerste beurt:

| Policy | P(KLAAR) |
|---|---|
| uniform over 580 toegestane acties | 1,7 × 10⁻³ |
| **B.001 — de warm start** | **2,8 × 10⁻¹⁰** |
| B.002 zonder bonus (1M) | 1,8 × 10⁻⁸ |
| E.002 mét bonus (1M) | 2,8 × 10⁻⁹ |

Over ~1M beurt-samples per seed is het verwachte aantal keren dat `KLAAR`
überhaupt geprobeerd wordt **0,0003** — eens in de drieduizend runs. PPO
versterkt alleen wat het sampelt, dus met een bonus van 30 in plaats van 3
was er exact hetzelfde gebeurd.

**Waarom die logit zo diep zakt.** Tijdens B.001 leverde `KLAAR` nooit iets
op, en elke keer dat een andere actie beloond werd, drukte dat hem verder weg.
Na 200k steps neemt de warm start dat oordeel mee.

**Het palette-masker beschermt ongebruikte acties juist.** Een gemaskeerde
actie krijgt geen gradient en houdt zijn initialisatie; `KLAAR` is nooit
gemaskeerd — hij mag altijd — en wordt daarom actief vermorzeld. De acties
die we bewust weglaten blijven bruikbaar, de actie die altijd mocht maar nooit
loonde is kapot.

**Gevolg voor het ontwerp:** een nieuwe beloning op een bestaande actie moet
gepaard gaan met het herstel van de bereikbaarheid van die actie — óf de
beloning moet vanaf de eerste task bestaan, zodat de logit nooit wegzakt. Dat
laatste is de route die we nemen (E.003).

---

## F26 — Twee identieke runs verschillen 0,99 tegen 0,62

**2026-08-07** · dezelfde task, seed, budget, warm start én reward — de
`klaar_bonus` van E.002 is nooit uitbetaald, dus beide runs kregen exact
dezelfde beloningen

| seed | run A (F24) | run B (E.002) |
|---|---|---|
| 0 | 1,0000 | 1,0000 |
| **1** | **0,9883** | **0,6230** |

Iteratie 1 is nog tot vier decimalen identiek (0,1719 in beide, `mean_reward`
5,203); de paden lopen daarna uiteen. Oorzaak: **torch is op CUDA standaard
niet-deterministisch** — cuDNN kiest algoritmes per aanroep en atomics in de
backward pass tellen in wisselende volgorde op. Die verschillen stapelen zich
over honderden iteraties op tot een ander leerpad.

**Betekenis — dit raakt elke vergelijking die we doen.** De spreiding *binnen*
één seed is even groot als de spreiding *tussen* seeds. Een verschil als F22
(0,670) versus F24 (0,930) is met deze ruis niet hard toe te schrijven aan de
wijziging die ertussen zat; het kan deels ruis zijn.

Wat daaruit volgt, en nog niet gedaan is:

1. `torch.use_deterministic_algorithms(True)` plus `CUBLAS_WORKSPACE_CONFIG`,
   zodat een run bit-reproduceerbaar wordt. Kost snelheid — hoeveel is niet
   gemeten
2. Zolang dat er niet is: **meer seeds** en de spreiding rapporteren, en geen
   conclusie trekken uit een verschil dat kleiner is dan de spreiding
3. Metingen mét een groot, binair effect (zoals `klaar_rate` 0 → niet-0)
   blijven wél betrouwbaar; die gaan niet verloren in deze ruis

---

## F27 — De klaar-bonus werkt, en 400k maakt hem betrouwbaar

**2026-08-07** · `train.py --task B.001 --klaar-bonus 3.0` · 3 seeds, 512
envs · `experiments/runs/2026-08-07-B.001-klaar-400k/`

Aanleiding: gemeten dat de policy zijn zes beurten altijd volmaakt en na de
juiste zet nog vijf beurten belts door het veld strooit. `KLAAR` is namelijk
een **gedomineerde actie** — nul opbrengst, net als een nutteloze plaatsing,
maar hij sluit alle latere zetten uit. De bonus maakt hem lonend:

    klaar_bonus × (build_steps − beurt) / (build_steps − 1) × [er is geproduceerd]

| Budget | seeds die `klaar` leren | `klaar_beurt` | `frac_nonzero` |
|---|---|---|---|
| 200k (E.003) | **2 van 3** | 2,41 / — / 2,14 | 0,997 ± 0,003 |
| **400k** | **3 van 3** | **2,01 / 2,01 / 2,00** | **0,998 ± 0,001** |

**2,00 is het theoretisch minimum**: bouwen in beurt 1, klaar in beurt 2 —
eerder kan niet, want in de beurt waarin hij klaar zegt plaatst hij niets
meer. `mean_reward` 33,40 = 31 basis + 2,4 bonus (3,0 × ⅘), op de komma.

**Waarom 200k niet genoeg was.** Het verloop van seed 0 laat een vallei zien:

| iteratie | `frac_nonzero` | `klaar_rate` |
|---|---|---|
| 1 | 0,01 | 0,012 |
| 10 | 0,54 | 0,002 |
| **20** | **1,00** | **0,000** |
| 30 | 1,00 | 0,332 |
| 60 | 1,00 | 1,000 |

`KLAAR` wordt aanvankelijk toevallig geprobeerd, **verdwijnt volledig** rond
iteratie 20 terwijl de policy leert bouwen — want zolang er niets
geproduceerd wordt betaalt de bonus niets — en wordt **herontdekt** zodra de
productie staat. Bij 200k had seed 1 na die vallei te weinig kans over; bij
400k halen alle drie het.

**De hoofdtaak lijdt er niet onder** (0,998 tegen 1,000 zonder bonus, F19) en
`illegal_rate` zakt naar 0,000–0,083 — gemeten met de **nieuwe noemer**
(alleen werelden die nog mochten plaatsen), dus dat is een echte verbetering
en geen boekhoudeffect.

---

## F28 — De klaar-kennis draagt over, en de policy weet wanneer hij goed zit

**2026-08-07** · `train.py --task B.002 --total-steps 500000 --klaar-bonus 3.0
--init <B.001-400k>` · `experiments/runs/2026-08-07-B.002-klaar-500k/`

### De warm start draagt een gedrag over, niet alleen een score

Bij **iteratie 1**, vóór enige training op B.002:

| seed | `frac_nonzero` | `klaar_rate` | `klaar_beurt` |
|---|---|---|---|
| 0 | 0,164 | **0,996** | 2,04 |
| 1 | 0,203 | **0,994** | 2,00 |
| 2 | 0,186 | **0,996** | 1,98 |

Waar [F25](#f25--e002-een-bonus-op-een-onbereikbare-actie-leert-niets) liet
zien dat een warm start een actie kan *vermorzelen*, blijkt hier dat een
gelérd gedrag volledig meereist — inclusief de timing. Dat is sterker bewijs
voor transfer dan `frac_nonzero`, want het is een specifiek gedrag.

### Hij zegt klaar precies als het klopt

Eindpolicy, 512 werelden × 8 episodes, greedy:

| seed | scoort & klaar | scoort, géén klaar | faalt & klaar | faalt, géén klaar |
|---|---|---|---|---|
| 0 | 0,613 | **0,000** | **0,000** | 0,387 |
| 1 | 0,806 | **0,000** | **0,000** | 0,194 |
| 2 | 0,782 | **0,000** | **0,000** | 0,218 |

Perfecte scheiding in beide richtingen, bij alle drie de seeds. De vrees dat
de bonus tot voorbarig stoppen verleidt is daarmee weerlegd.

Waarschijnlijk is dit niet een aparte "controleer of het af is"-vaardigheid
maar dezelfde herkenning van twee kanten: waar hij de situatie kent plaatst
hij goed én durft hij te stoppen. Bruikbaar is het hoe dan ook:
**`klaar_rate` is daarmee een gratis kwaliteitsmeter** — ligt hij op
`frac_nonzero`, dan weet de policy wanneer hij goed zit.

### Maar het leren wordt er wél door geblokkeerd

Verloop, alle drie de seeds hetzelfde patroon (voorstel van Koen, hier
geverifieerd):

| fase | seed 0 | seed 1 | seed 2 |
|---|---|---|---|
| **overerven** — `klaar` ~0,99, `frac_nonzero` vastgepind op ~0,20 | tot 122k | tot 122k | tot 122k |
| **afleren** — `klaar_rate` stort in | 0,25 @ 307k | 0,09 @ 307k | 0,09 @ 245k |
| **leren** — `frac_nonzero` springt | 0,60 @ 307k | 0,79 @ 368k | 0,81 @ 245k |
| **opnieuw stoppen** | 0,58 | 0,54 | 0,78 |

`frac_nonzero` komt pas los **nadat** de klaar-rate is ingestort. Het
mechanisme ligt voor de hand: wie in beurt 2 stopt doet één plaatsing per
episode in plaats van zes, kan zijn fout niet corrigeren, en ziet dus nooit
dat een andere cel wél werkt. Die afleerfase kost ongeveer **de helft van het
budget**.

### Waarom een proportionele bonus dat niet oplost

Voorstel (E.004): `klaar_bonus × factor × min(1, geproduceerd / 26)` in plaats
van een drempel, zodat te vroeg stoppen automatisch duur wordt. Gemeten wat
het gat vullen oplevert per beurt waarin je het vult:

| `settle_ticks` | beurt 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| 600 (default) | 26,0 | 26,0 | 26,0 | 26,0 | 26,0 | 26,0 |
| 60 | 9,0 | 9,0 | 9,0 | 9,0 | 7,4 | 5,4 |
| 0 | 6,0 | 6,0 | 6,0 | 6,0 | 4,2 | 1,9 |

Verkeerde cel: **0,0**, en de verdeling over alle werelden is `[0]` of 26 —
er zit niets tussen. Op deze taak is `min(1, geproduceerd/26)` dus **exact
identiek** aan `(geproduceerd > 0)`; de wijziging zou dezelfde getallen
opleveren. De aanlooptijd van de keten domineert, niet de resterende tijd:
zelfs zonder settle-ticks zijn beurt 1 tot 4 niet te onderscheiden.

**De diagnose klopt, de remedie grijpt niet aan.** Wat wél nodig is, is de
controlerun: dezelfde task, hetzelfde budget, dezelfde warm start, alleen de
bonus uit — zie F29.

---

## F29 — De controlerun, en waarom `frac_nonzero` op B.002 een telling is

**2026-08-07** · twee runs, identiek op één ding na: `--klaar-bonus 3.0` aan
of uit. Beide B.002, 500k, 3 seeds, warm vanaf `B.001-klaar-400k`.

| | seed 0 | seed 1 | seed 2 | gemiddeld |
|---|---|---|---|---|
| met bonus | 0,598 | 0,773 | 0,777 | 0,716 |
| **controle** | 0,598 | 0,980 | 0,777 | **0,785** |

### De metriek is discreet — dat verandert hoe je álles hier leest

Seeds 0 en 2 eindigen **exact gelijk** in beide runs. Uitgesplitst per
gatpositie (`scripts/b002_per_gat.py`) blijkt waarom: elke positie scoort
**0,000 of 1,000**, nooit iets ertussen.

| Waarde | Betekenis |
|---|---|
| 0,598 | 3 van de 5 posities gekend |
| 0,777 | 4 van de 5 |
| 0,980 | 5 van de 5 |

`frac_nonzero` op B.002 heeft dus **zes mogelijke uitkomsten**, en één positie
is 0,2. Het verschil van 0,716 tegen 0,785 is *één positie in één seed* — geen
effect van de bonus.

**Dit verklaart F26 achteraf.** Die "0,99 versus 0,62 bij identieke config"
was 5-van-5 tegen 3-van-5: twee posities, niet een subtiele afwijking. Met
drie seeds meet je effectief drie gehele getallen tussen 0 en 5.

**Praktisch:** rapporteer B.002 per positie, niet als gemiddelde. Een score
met twee decimalen suggereert precisie die er niet is.

### Wat de bonus wél en niet doet

Consistent patroon, maar klein — het moment waarop het leren losspringt:

| | met bonus | controle |
|---|---|---|
| seed 0 | 279k | 276k |
| seed 1 | 304k | **221k** |
| seed 2 | 172k | **120k** |

Twee van de drie seeds leren 50–85k steps eerder zónder bonus, wat past bij
de afleerfase uit [F28](#f28--de-klaar-kennis-draagt-over-en-de-policy-weet-wanneer-hij-goed-zit).
Met een metriek die in stappen van 0,2 beweegt is dat niet hard te maken.

Het duidelijkste verschil is categorisch: **zonder bonus verdwijnt het
klaar-gedrag volledig** (`klaar_rate` 0,000 / 0,006 / 0,002). Precies wat je
van een gedomineerde actie verwacht.

**Conclusie.** De bonus kost mogelijk wat leersnelheid; het scoreverschil
verdwijnt in de korreligheid van de meting. Wat hij oplevert is wel hard: een
gedrag dat perfect met succes correleert (F28), waarmee `klaar_rate` een
gratis kwaliteitsmeter wordt en het strooien verdwijnt.

---

## F30 — Bij vol budget kost de klaar-bonus niets, en het gedrag herstelt volledig

**2026-08-07** · `train.py --task B.002 --total-steps 1000000 --klaar-bonus
3.0 --init <B.001-klaar-400k>` · `experiments/runs/2026-08-07-B.002-klaar-1M/`

| Budget | posities gekend | `klaar_rate` | `klaar_beurt` |
|---|---|---|---|
| 500k met bonus | 11/15 | 0,58 / 0,54 / 0,78 | 2,35 / 2,81 / 2,09 |
| 500k controle | 12/15 | 0,00 / 0,01 / 0,00 | — |
| **1M met bonus** | **14/15** | **0,81 / 1,00 / 0,99** | **2,00 / 2,02 / 2,01** |
| 1M zonder bonus (F24) | 14/15 | n.v.t. | n.v.t. |

**De bonus kost geen eindkwaliteit.** Veertien van de vijftien posities, met
én zonder. De afleerfase uit F28 is een tijdelijke dip: bij 500k zichtbaar
(één positie, binnen de ruis), bij 1M verdwenen.

**`klaar_beurt` staat op het theoretisch minimum** — 2,00 / 2,02 / 2,01,
gelijk aan B.001. Bouwen in beurt 1, stoppen in beurt 2.

### De klaar-rij is een exacte kopie van de score-rij

Per gatpositie (`scripts/b002_per_gat.py`):

| | x=4 | x=5 | x=6 | x=7 | x=8 |
|---|---|---|---|---|---|
| seed 0 — score | **0,000** | 1,000 | 1,000 | 1,000 | 1,000 |
| seed 0 — zegt klaar | **0,000** | 1,000 | 1,000 | 1,000 | 1,000 |
| seed 1 en 2 — score | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 |
| seed 1 en 2 — zegt klaar | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 |

Vijftien cellen, vijftien keer dezelfde waarde. Seed 0 kent x = 4 niet **en
zwijgt daar als enige**. Dat bevestigt F28 op positieniveau: de policy weet
per situatie of zijn oplossing werkt.

**Praktisch gevolg.** `klaar_rate` is daarmee een bruikbare
kwaliteitsindicator tijdens een run: wijkt hij af van `frac_nonzero`, dan is
er iets aan de hand — te vroeg stoppen (klaar hoger) of onzekerheid over een
werkende oplossing (klaar lager).

---

## F31 — B.003 wordt niet geleerd: de FC-head generaliseert niet

**2026-08-08** · `train.py --task B.003 --seeds 0 1 2 --total-steps 1000000
--klaar-bonus 3.0 --init <B.002-klaar-1M>` ·
`experiments/runs/2026-08-08-B.003-warm-1M/`

| | |
|---|---|
| `frac_nonzero` (3 seeds) | **0,238 ± 0,019** |
| Random vloer | 0,0139 |
| Scripted plafond | 1,0000 |
| Hypothese vooraf | ≥ 0,80 — **verworpen** |

| seed | bij iteratie 1 | hoogste onderweg | eind |
|---|---|---|---|
| 0 | 0,043 | 0,297 | 0,244 |
| 1 | 0,045 | 0,252 | 0,221 |
| 2 | 0,037 | 0,248 | 0,221 |

**Dit is een plafond, geen budgetprobleem.** Drie aanwijzingen, en ze wijzen
alle drie dezelfde kant op:

1. **De seeds zijn het eens** (0,22 / 0,22 / 0,24). Geen spreiding zoals in
   F26 — dit is waar de architectuur uitkomt, niet waar het toeval eindigde.
2. **De curve daalt al.** Piek 0,297, eind 0,244. Bij B.002 op 300k steeg hij
   nog (F22 → F24); hier is het hoogtepunt gepasseerd. Meer steps of
   `--resume` lost dit niet op.
3. **De warm start bracht vrijwel niets over.** 0,04 bij iteratie 1, waar de
   B.002-policy op zijn eigen task op 1,000 stond.

**Het scherpste signaal zit in `klaar_rate`.** Die staat op 0,02 terwijl
`frac_nonzero` op 0,24 staat. Op B.002 lagen die twee **exact** op elkaar
(F30, vijftien van de vijftien cellen): daar wist de policy per wereld of zijn
zet klopte. Hier scoort hij 24 % zónder het te herkennen — een grove gok die
vaak genoeg raak is, geen zoekgedrag.

**Betekenis. [F22](#f22--b002-warm-gestart-067-en-het-is-een-lookup-tabel) was
uiteindelijk toch juist, alleen niet toetsbaar op vijf werelden.** De
actor-head is één FC-laag van 9216 → 2162 en leert per positie een apart pad;
niets deelt "een gat op x hoort bij de actie op x" over posities heen. Bij
vijf werelden is die tabel te leren (F24, F30), bij 10 603 niet. [F24](#f24--hetzelfde-met-1m-steps-twee-van-de-drie-seeds-halen-het-plafond)
weerlegde F22 op B.002 en dat blijft staan — maar het generaliseerde niet
naar een grotere wereldruimte.

**Wat hieruit volgt.** Een moeilijkere task bouwen heeft geen zin zolang dit
staat: de volgende stap is de **gefactoriseerde of volledig convolutionele
head** uit [`ARCHITECTURE.md`](ARCHITECTURE.md) §Actie — een logit per cel uit
een conv-laag, translatie-equivariant, zodat het patroon over posities gedeeld
wordt. B.003 is nu het vergelijkingspunt: 0,238 ± 0,019, met een baseline die
in drie seeds reproduceert.

---

## F32 — De furnace op coal: constanten, vloer en de prijs van laat bouwen

**2026-08-08** · constanten van de [wiki](https://wiki.factorio.com/Stone_furnace),
de rest gemeten

### De constanten

| | Factorio | factosim (4× snellere tick, F9) |
|---|---|---|
| stone furnace | 2×2, crafting speed 1, 90 kW | 2×2 ✓ |
| iron ore → plate | 3,2 s = 192 ticks | **48** — dat wás al `furnace_ticks` |
| coal | 4 MJ | 4 MJ ÷ 90 kW = 44,4 s → **667 ticks** |
| platen per coal | 13,9 | **13** (vastgelegd in een test) |

Dat `furnace_ticks` al exact klopte is geen toeval maar het resultaat van de
ijking uit F9; de brandstof sluit daar nu op aan.

### F1 verandert niet

De plaatketen met coal-bron levert **24 platen** in 1200 ticks — identiek aan
vóór de burner-wijziging. De furnace was al de bottleneck, dus brandstof kost
geen doorvoer zolang er genoeg is. Gemeten, niet aangenomen.

Zonder brandstof: **0 platen**, en het erts stapelt op in `buf_in`. Dat is de
tegenproef die in `tests/test_sim.py` staat — anders lijkt een task straks
onoplosbaar terwijl alleen de coal ontbreekt.

### B.004: de vloer is praktisch nul

| | |
|---|---|
| Random vloer | **0,010 %** (1 van 10 240) |
| Scripted plafond | 1,000 · 16,0 platen |
| Juiste zetten | 2 |
| Palette | inserter (576 acties) |

Twee zetten, en daarmee valt de vloer van de klif die F13 beschrijft. **B.004
is niet zelfstandig leerbaar** en hangt volledig aan de warm start — precies
zoals B.012/B.013 in de oude ladder.

### Wat laat bouwen kost

De furnace kan pas beginnen als het erts erin gaat, dus wie later plaatst
produceert korter. Beide inserters in beurt *k* geplaatst:

| `settle_ticks` | beurt 1 | beurt 3 | beurt 5 | verlies |
|---|---|---|---|---|
| **600** (default) | 16,0 | 15,0 | 14,0 | **12,5 %** |
| 1200 | 28,9 | 28,0 | 26,0 | 10 % |
| 2400 | 53,9 | 53,0 | 51,0 | 5,4 % |

**Betekenis.** Snel bouwen is een echte maar kleine optimalisatie: twee platen
van de zestien, ofwel ~10 % van de totale beloning inclusief de
first-item-bonus. Groot genoeg om te vinden zodra de task beheerst wordt, te
klein om het zoeken te sturen.

**De hoofdmetriek blijft schoon**: `frac_nonzero` is binair, timing raakt
alleen `mean_produced`. En let op de richting — een **langere** episode maakt
het effect *kleiner*, niet groter.

**Anders dan op B.002 is de opbrengst hier gradueel** (14–16 in plaats van
0-of-26). Het voorstel uit [F28](#f28--de-klaar-kennis-draagt-over-en-de-policy-weet-wanneer-hij-goed-zit)
om de klaar-bonus proportioneel te maken zou op deze task dus wél aangrijpen.

---

## F33 — B.003 groeit logaritmisch: +0,058 per verdubbeling

**2026-08-08** · `train.py --task B.003 --klaar-bonus 3.0`, warm vanaf B.002,
verlengd met `--resume`

| Budget | `frac_nonzero` | groei |
|---|---|---|
| 1M | 0,238 ± 0,019 | |
| 2M | 0,296 ± 0,038 | **+0,058** |
| 4M | 0,354 (2 seeds) | **+0,058** |

**Dat is geen budgetprobleem meer.** Bij een constante toename per
verdubbeling zijn er vanaf 0,354 nog **elf verdubbelingen** nodig om 1,0 te
halen — ruim 8 miljard env-steps, ongeveer twee maanden rekenen op de
RTX 5080. Doorgaan werkt in theorie en niet in de praktijk.

### Drie verklaringen getoetst, drie weerlegd

| Hypothese | Meting | Uitkomst |
|---|---|---|
| Het curriculum leerde hem "rij 7" (B.001/B.002 hadden die vast) | score op rij 7 versus de andere rijen, 3 seeds | **geen verschil**: +0,04 / +0,01 / −0,05 |
| Hij verspilt beurten door te herhalen | greedy versus sampled | sampled probeert **65 % meer** verschillende cellen (4,78 tegen 2,89) en scoort **niet beter** (0,315 tegen 0,329) |
| Te weinig budget | 1M → 2M → 4M | logaritmisch, zie boven |

### Wat de policy wél doet

512 werelden, greedy, na 2M:

| | |
|---|---|
| plaatsingen per episode | 5,85 van 6 — hij gebruikt zijn beurten |
| **verschillende** cellen | 2,87 — dus hij herhaalt ongeveer de helft |
| heeft de juiste cel ooit geprobeerd | 0,451 |
| scoort | 0,352 |
| juiste **kolom**, foute rij | **69,8 %** |
| juiste **rij**, foute kolom | 33,8 % |

Hij vindt de kolom twee keer zo vaak als de rij. Om te weten wélke lege cel
het gat is moet je de keten aan beide kanten volgen; het netwerk heeft twee
3×3-lagen en ziet dus **5×5** per cel, terwijl een keten tot tien tegels lang
is. Dat hij op 45 % de juiste cel raakt past bij "lokaal iets zien", niet bij
"de keten overzien".

### De schaal van het probleem

| bord | werelden | acties in het palette |
|---|---|---|
| 8×8 | 490 | 256 |
| 10×10 | 3 379 | 400 |
| 12×12 | 10 603 | 576 |

Meetopzet voor de vervolgvraag: lukt B.003 op een kleiner bord wél, dan is
het bereik en schaal; blijft hij overal rond 0,3, dan is het de schaarste van
het signaal. **Let op de dubbelzinnigheid van 8×8**: dat bord heeft óók een
veel kleinere wereldruimte (490), en dat is dicht bij wat aantoonbaar
memoriseerbaar is (F30). 10×10 is daarom het informatievere punt.

### De warm start levert niets op

**2026-08-08** · zelfde task, zelfde budget, alleen `--init` weggelaten

| | `frac_nonzero` bij 1M | bij iteratie 1 |
|---|---|---|
| warm vanaf B.002 | 0,238 ± 0,019 | 0,040 |
| **koud** | **0,268 ± 0,031** | 0,018 |

Het verschil valt binnen de spreiding, maar de richting is eenduidig: de warm
start geeft een voorsprong bij de start — 0,040 tegen 0,018, ruim boven de
vloer van 0,014 — en die is na een miljoen steps volledig verdampt.

**Dat raakt SC2 rechtstreeks.** De kernaanname van het curriculum is dat
kennis zich opstapelt. Hier stapelt niets op: wat B.001 en B.002 opleverden
was het memoriseren van vijf gatposities (F30), en dat blijkt geen bruikbare
basis voor een taak met 10 603 werelden. Het is ook geen *hindernis* — koud
en warm eindigen op hetzelfde punt — maar de ketting draagt niet.

### De schaalcurve: een constante factor boven de vloer

**2026-08-08** · B.003 from scratch, 1M, 3 seeds, per bordformaat

| bord | werelden | palette | `frac_nonzero` | vloer | **factor** |
|---|---|---|---|---|---|
| 8×8 | 490 | 256 | 0,835 ± 0,113 | 0,0447 | **18,7×** |
| 10×10 | 3 379 | 400 | 0,479 ± 0,031 | 0,0237 | **20,2×** |
| 12×12 | 10 603 | 576 | 0,278 ± 0,052 | 0,0139 | **20,0×** |

**De policy presteert overal precies ~20× de vloer.** Dat sluit beide
verklaringen uit die tot dan toe op tafel lagen:

- **Was het bereik het probleem** (5×5 zicht per cel), dan zou hij op 8×8 een
  regel leren en richting 1,0 gaan — niet netjes 20× de vloer blijven.
- **Was het memoriseren**, dan zou de score instorten zodra de wereldruimte de
  tabelgrootte overschrijdt: een knik tussen 490 en 3 379. Die knik is er niet.

Wat hij leert is een **grove heuristiek die de zoekruimte met factor 20
verkleint**, en verder niets. Dat 8×8 er goed uitziet komt doordat 20× een
hoge vloer daar toevallig bijna 1,0 is — niet doordat hij het daar begrepen
heeft.

**Gevolg voor de aanpak.** Meer capaciteit of meer bereik lost dit niet op;
die waren gericht op het verkeerde probleem. Wat ontbreekt is *informatie*:
het signaal onderscheidt "één tegel ernaast" niet van "volstrekt fout".

### Het signaal is extreem schaars

Ongeveer 30 % van de episodes levert iets op, en binnen zo'n episode komt de
beloning pas als de keten af is: ruwweg **5 % van de (situatie, zet)-paren
geeft signaal**. De overige 95 % is exact nul — niet "bijna goed". Een
mislukte poging leert de agent niets over hoe dichtbij hij was.

---

## F34 — "Vul het ene gat" is binair; geen reward-vorm maakt daar een helling van

**2026-08-08** · `transport_bonus` gebouwd (beloning per tegel dat een item
dichter bij het doel komt) en gemeten vóór er getraind werd

### Op B.003 geeft het niets

Eén belt geplaatst, verder niets doen:

| zet | transport | erts | beloning |
|---|---|---|---|
| het gat dichten (juist) | 137 | 26,1 | **37,90** |
| één tegel ernaast | 5 | 0,0 | 0,24 |
| ver weg in de hoek | 5 | 0,0 | **0,27** |

**Eén tegel ernaast is even waardeloos als de verste hoek van het bord.** Dat
is geen tekort van de beloning maar van de taak: er is één gat, het erts stopt
daar, en waar je je belt ook neerlegt er ontstaat geen tussentoestand.

**Dus B.001 t/m B.003 zijn intrinsiek alles-of-niets.** Dat verklaart achteraf
waarom ze zo hardnekkig zijn, en waarom geen enkele hoeveelheid budget (F33)
of netwerkcapaciteit helpt: er valt niets te interpoleren.

### Op een keten die je opbouwt is er wél een helling

Drill, inserter en kist staan; de belts ertussen worden stuk voor stuk gelegd:

| belts | transport | erts | bij `transport_bonus=0,05` |
|---|---|---|---|
| 0 | 0 | 0 | 0,00 |
| 1 | 0 | 0 | 0,00 |
| 2 | 1 | 0 | 0,05 |
| 3 | 3 | 0 | 0,15 |
| 4 | 6 | 0 | 0,30 |
| **5 (compleet)** | **107** | 26 | **5,35** |

Elke extra belt levert meer op — dat is precies wat op de gat-taken ontbreekt.
Maar de helling is **achttien keer vlakker dan de eindsprong**: een onafgemaakte
keten loopt vol en staat dan stil, dus vier belts dragen samen maar zes tegels.
En de eerste belt geeft nul, want een item dat nergens heen kan beweegt niet.

**Conclusie: de dichtere beloning en de grotere taak horen bij elkaar.** Los
van elkaar doet geen van beide iets. Een opbouwtaak zonder transport-reward
heeft vloer nul (F13); een transport-reward op een gat-taak heeft geen
gradiënt. Samen is het de eerste opzet waarin een taak met vloer nul in
principe leerbaar is.

### Wat er gebouwd is

| | |
|---|---|
| `sim.doel_afstand` | Manhattan-afstand per cel tot het doel; een task vult hem, net als `chest_bron` |
| `sim.transport` | teller per wereld: hoeveel tegels dichter bij het doel er getransporteerd is |
| `env.transport_bonus` | beloning per tegel vooruitgang, **default 0** |
| `env.dode_belt_straf` | aftrek per zelf geplaatste belt die nooit iets droeg, **default 0**, en **alleen als er geproduceerd is** |

Vooruitgang en niet beweging, want een **lus** van belts levert 39 bewegingen
op voor nul opbrengst — 30 % van een werkende keten. Met afstandsafname is een
lus netto nul, en een belt die van het doel af wijst zelfs negatief.

De voorwaarde op de straf is dezelfde les als bij F25: onvoorwaardelijk zou
niets bouwen de veiligste zet worden (7,2 dode belts × straf tegen een
verwachte opbrengst van 0,43 op B.003), en dan sterft de exploratie.

---

## F35 — Vier beloningsvormen op B.005, geen enkele geeft een gradiënt

**2026-08-08** · B.005, 1M steps, `--klaar-bonus 3.0`, seed 0

| Conditie | `frac_nonzero` | **entropie** |
|---|---|---|
| geen dichte bonus | 0,0625 | 5,33 |
| `transport 0,05` | ~0,05 (afgebroken 827k) | 5,42 |
| `transport 0,4` | ~0,05 (afgebroken 614k) | 5,75 |
| `nabij 1,0` | 0,0605 | 5,52 |

Vloer 0,038, plafond 1,000, maximale entropie 6,36. **In elke conditie bleef
de entropie boven 5,3.** Ter vergelijking: op B.001 t/m B.003 zakte die naar
2,4–3,1 zodra er iets te leren viel. Op B.005 heeft nog geen enkele opzet een
gradiënt opgeleverd.

### Dit sluit een hele klasse oplossingen uit

De drie bonussen dekken de plausibele vormen: belonen op **resultaat**
(transport), op **voortgang** (doelplan-cellen) en op **nabijheid**.
Bereikbaarheid onder random spel, 512 werelden:

| | aandeel werelden met signaal |
|---|---|
| transport-winst > 0 | 11,7 % |
| ≥ 1 juiste doelcel | 36,9 % |
| **nabijheidsbeloning > 0** | **95,9 %** |

**De nabijheidsbonus loste het bereikbaarheidsprobleem volledig op** — 96 %
van de werelden krijgt signaal — **en de agent volgde het ook**:
`mean_reward` klom van 2,86 naar 3,48. Maar `frac_nonzero` bewoog niet mee.

**Het signaal is dicht en wordt gevolgd; het wijst alleen niet naar de
oplossing.** De ring rond een doelcel levert 0,5 tegen 1,0 op de cel zelf, en
ernaast staan is veel makkelijker te vinden dan erop. Daarmee wordt "bijna"
het optimum in plaats van een opstap — een hint die bereikbaar én suboptimaal
is, is een val.

**Conclusie: laat de reward-route rusten.** Wat overblijft is schaal (test
loopt: B.005 op 8×8, waar dezelfde krimp B.003 van 27 % naar 84 % bracht) en
daarna de architectuur — de `Linear(9216 → 2162)`-head die op B.003 een
constante factor ~20× boven de vloer gaf, ongeacht bordgrootte (F33).

---

## F36 — B.005 is leerbaar op 8×8, en het bord doet het werk — niet de bonus

**2026-08-08** · B.005, 1M steps, `--klaar-bonus 3.0`, seeds 0/1/2

Eerste positieve resultaat op B.005. En, na een gepaarde controle: de winst
komt volledig van de bordgrootte.

| Conditie | `frac_nonzero` | vloer | boven vloer | **entropie** |
|---|---|---|---|---|
| 12×12, geen bonus | 0,0518 | 0,0344 | 1,5× | 5,33 |
| 8×8, `nabij 1,0` | 0,5192 ± 0,043 | 0,1523 | 3,41× | 3,05 |
| **8×8, geen bonus** | **0,5274 ± 0,019** | 0,1523 | **3,46×** | **3,08** |

```
python scripts/train.py --task B.005 --seeds 0 1 2 --total-steps 1000000 \
    --klaar-bonus 3.0 --grid 8 --name B.005-grid8-geen-nabij
```

### De nabijheidsbonus doet niets

Per seed liggen de eindentropieën bovenop elkaar — 3,17/2,72/3,26 mét bonus
tegen 3,14/2,93/3,17 zonder. Het verschil in `frac_nonzero` (0,008) is kleiner
dan de spreiding bínnen één conditie (±0,019).

Dat is de gunstige uitkomst: de hint verklapte de doellocatie, dus elk
resultaat ermee zou de vraag oproepen of de agent de taak leerde of de hint
volgde. Die twijfel is weg — **`nabij_bonus` hoort niet in vervolgmetingen.**

### Waarom dit een ander soort resultaat is dan F33

Op B.003 lag de score op élke bordgrootte ~20× de vloer (8×8, 10×10, 12×12).
Een constante factor betekent dat de policy meeschaalt met het toeval en niets
oplost. Hier is de factor 3,46× — de vloer steeg 4,4× door het kleinere bord,
de score 10×. **De curve loopt niet mee met de vloer, dus er wordt echt iets
geleerd.**

De entropie bevestigt het: 5,55 → 3,08, voor het eerst onder 5 op B.005. Dat
was vooraf als criterium vastgelegd. Op de vier reward-varianten van F35 bleef
hij overal boven 5,3.

### Wat dit betekent

De taak is leerbaar; de architectuur schaalt niet mee met het bord. De
`Linear(9216 → 2162)`-head moet per bordgrootte opnieuw leren — een
checkpoint van 8×8 past niet op 12×12. Daarmee zijn er twee routes:

1. **Curriculum over bordgrootte** — 8×8 → 10×10 → 12×12, maar zonder warm
   start tussen de stappen, dus zonder overdracht. Meet of de kleine taak
   überhaupt iets nalaat.
2. **Convolutionele head** — bordonafhankelijk, maakt warm start over
   groottes wél mogelijk. Groter werk, maar het lost de oorzaak op.

`illegal_rate` loopt in beide 8×8-condities op naar ~0,58 terwijl de score
stijgt. Dat is nog onverklaard en verdient een aparte meting.

---

## F37 — De policy herhaalde zijn eigen zetten; het masker wist niets van de wereld

**2026-08-09** · diagnose op bestaande checkpoints, geen nieuwe training

`action_mask()` maskeerde uitsluitend op **entiteitstype**. `sim.place()`
weigert op drie gronden — footprint over de rand, cel al bezet, drill niet op
erts — en geen daarvan zat in het masker. De agent mocht dus onbeperkt mikken
op cellen waar al iets stond.

| | illegal | mikt op eigen cel | unieke cellen |
|---|---|---|---|
| B.005 8×8, random | 27,6 % | 8,7 % | 14,3 van 16 |
| B.005 8×8, **getraind** | **59,6 %** | **33,6 %** | **8,5 van 16** |
| B.003 12×12, random | 13,2 % | 1,4 % | 5,9 van 6 |
| B.003 12×12, **getraind** | **39,6 %** | **11,2 %** | **4,8 van 6** |

**De getrainde policy plaatste slechter dan random**, en dat is geen ruis maar
een mechanisme: hij convergeert op een goede cel, vult die, en blijft er de
rest van de episode op mikken. Zijn effectieve budget kromp van 16 naar 8,5
zetten — en het werd **erger naarmate de entropie zakte**, dus precies wanneer
hij begon te leren. Dit verklaart de oplopende `illegal_rate` die bij F36 nog
onverklaard was.

### De ingreep, en wat hij met de vloer doet

`--dyn-masker` maskeert per wereld per beurt wat `place()` toch zou weigeren.
`--frontier` snijdt daarbovenop alles weg dat nergens aan grenst — geen
spelregel (in Factorio mag je overal bouwen) maar een nuttigheidsregel: een
losse belt kan niets vervoeren. Geen oplossing verdwijnt, want een werkende
keten is aaneengesloten; alleen de volgorde ligt vast op "bouw voort".

Keuzeruimte op B.005 12×12: 144 cellen → 132 (leegte) → **16,5** (frontier).
Belt-acties 576 → 528 → **66**.

Random vloer, 512 werelden × 4 episodes:

| task | nu | +dyn | +frontier |
|---|---|---|---|
| B.001 12×12 | 0,0098 | 0,0122 | **0,0576** |
| B.003 12×12 | 0,0176 | 0,0171 | **0,0977** |
| B.005 12×12 | 0,0391 | 0,0435 | **0,0820** |
| B.005 8×8 | 0,1484 | 0,1636 | **0,2515** |

`illegal_rate` gaat naar exact 0,0 %. Doorvoerkosten 2–4 % (2162 → 2065
env-steps/s), verwaarloosbaar.

> **De vloer stijgt mee, dus elke vergelijking met F27–F36 vervalt.** Een run
> met masker hoort tegen de nieuwe vloer in deze tabel, niet tegen de oude.
> Op B.003 gaat random van 1,8 % naar 9,8 % — dat is vijf keer meer
> reward-variatie per batch, en dat is precies wat F3 als voorwaarde noemde.

Beide staan default uit; alle metingen tot en met F36 blijven reproduceerbaar.
Bewaakt door `tests/test_masker.py::test_masker_komt_overeen_met_place`, die
per actie per wereld toetst dat masker en `place()` het eens zijn — twee
kopieën van dezelfde regels lopen anders stil uiteen.

---

## F38 — C.001 wordt van koud opgelost tot het scripted plafond

**2026-08-09** · C.001, 1M steps, seed 0, `--dyn-masker --frontier
--transport-bonus 0.3 --klaar-bonus 3.0`

Eerste task van de C-ladder, en de eerste keer dat een task met een random
vloer van **exact nul** vanaf koud wordt opgelost.

| | |
|---|---|
| `frac_nonzero` | 0,0000 (random) → **1,0000** (scripted plafond) |
| entropie | 4,39 → **0,37** |
| `illegal_rate` | **0,000 de hele run** |
| klaar-beurt | **5,0** — één na de vierde zet, het vroegst mogelijke |
| erts geproduceerd | **29,0** — gelijk aan scripted |

Iteratie 20 (82k steps) zat al op 0,998. De policy is op 256 werelden
niet van de scripted oplossing te onderscheiden.

### Zonder dichte beloning was dit onmogelijk geweest

Vier belts precies goed raden gebeurt niet. Random, 512 werelden:

| conditie | mean_r | std | werelden met signaal |
|---|---|---|---|
| frontier, geen bonus | 0,000 | 0,000 | **0,0 %** |
| dyn + transport 0,3 | 0,012 | 0,059 | 4,1 % |
| **frontier + transport 0,3** | 0,088 | 0,159 | **27,1 %** |

**De frontier maakt de transport-bonus pas bruikbaar** — 27 % tegen 4 %, een
factor 6,6. Zonder bonus is de reward volstrekt vlak (std 0,000) en is geen
enkele hyperparameter de oorzaak van niet-leren (F3).

### Wat dit wel en niet zegt

**Wel:** de aanname dat een vloer van nul een warme start *vereist* klopt niet.
Een dichte beloning is een tweede weg naar hetzelfde. Dat raakt de redenering
onder SC2 — al is dit géén SC2, want daar gaat het om een task zónder
reward-variatie, en die is er hier wel via `transport`.

**Niet:** welk van de drie ingrepen het doet. `dyn_masker`, `frontier` en
`transport_bonus` stonden alle drie tegelijk aan. Voor een eerste run op een
nieuwe task is dat verdedigbaar — de vraag was "werkt het überhaupt" — maar de
ablatie moet nog. Ook: één seed (bewuste keuze), en een vaste opzet, dus er is
niets over generalisatie bewezen.

### Bijvangst: een bug in `CheckpointAgent`

`scripts/trace_episode.py` haalde het masker één keer op bij aanmaak, via het
statische `env.action_mask()`. Een policy die met het dynamische masker
getraind is speelde in de trace dus zonder dat masker — hij koos een bezette
cel, kreeg die geweigerd en herhaalde hem. Diezelfde trace toonde 0 erts
terwijl de training 1,0000 rapporteerde. Opgelost door het masker per zet op
te halen.

---

## F39 — C.001 is gememoriseerd, niet geleerd: onder de vloer op een nieuwe opzet

**2026-08-09** · de C.001-policy uit F38, greedy, 256 werelden, seed 777

Koens vraag na F38: is er iets geleerd of is het vooral gememoriseerd? Te
meten door dezelfde policy op een verspringende opzet los te laten.

| getest op | scoort | random vloer |
|---|---|---|
| C.001 zelf (vaste opzet) | **1,0000** | 0,0000 |
| B.005 (opzet + plek verspringen) | **0,0430** | 0,0820 |

**Niet alleen geen transfer — actief slechter dan willekeurig.** De policy
draait zijn ingesleten zetten af op cellen waar in deze wereld niets hoort,
en verbruikt daarmee budget dat random aan bruikbare plekken besteedt.

Dat is geen tegenvaller maar precies wat een vaste opzet oplevert: één wereld,
elke episode identiek, dus "leg belts op (7,5) t/m (7,8) en zeg klaar" is de
volledige oplossing. Er valt niets te generaliseren omdat er niets varieert.

**Wat F38 dan wél waard is:** het was een systeemtest, geen leertest. Hij
toont aan dat de machinerie werkt — masker, klaar-actie, dichte beloning,
`illegal_rate` op nul — en dat was op de B-ladder aantoonbaar niet zo (F37).
Zonder die bevestiging is een run op een moeilijkere task niet te duiden.

**Gevolg voor de warme start:** van C.001 warm starten op C.002 brengt een
policy mee die op die task ónder de vloer presteert. C.002 gaat daarom koud.

---

## F40 — C.002 leert wél op een variabele opzet, maar haalt het plafond niet

**2026-08-09** · C.002, 1M steps, seed 0, koud, `--dyn-masker --frontier
--transport-bonus 0.3 --klaar-bonus 3.0`

C.002 **is dezelfde task als B.005** — variabele opzet, eerste belt staat, de
agent legt de rest. Alleen de omstandigheden verschillen, dus het verschil is
toewijsbaar aan de ingreep.

| | B.005 (oud masker) | **C.002 (nieuw)** |
|---|---|---|
| `frac_nonzero` | 0,0518 | **0,2095** |
| vloer | 0,0344 | 0,0750 |
| **factor boven vloer** | 1,5× | **2,8×** |
| entropie | 5,33 (vlak) | **4,43 → 2,61** |
| `illegal_rate` | ~0,20 | **0,000** |

De entropie is het overtuigendst: op B.005 bleef die in vier reward-varianten
boven 5,3 (F35), hier zakt hij door tot 2,61 en blijft dalen aan het eind van
de run. `frac_nonzero` klimt monotoon van 0,080 (de vloer) naar 0,21.

### Wat er nog niet goed gaat

- **Het plafond is 1,0 en we zitten op 0,21.** Ver weg.
- **`klaar_rate` is 0,004** tegen 1,000 op C.001. Hij zegt vrijwel nooit dat
  hij klaar is, dus hij bouwt zijn budget van 16 vol met rommel. De trace
  bevestigt dat: een werkende keten plus een stuk of acht losse belts.
- Eén seed, en de run was nog niet uitgeleerd toen hij stopte.

### Bug: de baseline werd zonder masker gemeten

`baselines()` in `scripts/train.py` bouwde zijn env zonder de maskervlaggen
door te geven. De vloer in `config.json` van deze run (0,0344) komt dus uit
een ándere env dan waarin getraind is; de juiste is **0,0750**. Daarmee zou de
winst als 6,1× gelezen worden in plaats van 2,8× — meer dan twee keer te
gunstig. Opgelost; runs vanaf nu meten de vloer in dezelfde env.

Dezelfde klasse fout als in F38 (`CheckpointAgent`): het masker toevoegen
raakt elk punt waar een env gebouwd wordt, en elke plek die het vergeet meet
stilletjes iets anders.

---

## F41 — De instroomregel verdubbelt de score, maar de policy leert "naar rechts"

**2026-08-09** · C.002, 1M steps, seed 0, koud · Koens voorstel: een belt mag
alleen waar iets naartoe **duwt** — de kop van een keten.

Bij `frontier` groeit de keuzeruimte mee met de eigen rommel: binnen één
episode van 66 naar 101 acties, want elke nutteloze belt maakt vier nieuwe
cellen legaal. De instroomregel snijdt dat af bij de bron.

| | `frontier` | **+ `instroom`** |
|---|---|---|
| cellen bij de eerste zet | 16,5 | **0,97** |
| random vloer C.002 | 0,0750 | **0,1501** |
| random vloer C.001 | 0,0000 | **0,0296** |
| belts die random legt | 16,0 | **2,5** |
| `frac_nonzero` na 1M | 0,2095 | **0,4377** |
| factor boven vloer | 2,8× | 2,9× |
| `klaar_rate` | 0,004 | **0,67** |
| helling laatste kwart | +0,108/1M | **−0,012/1M** |

**De absolute score verdubbelt; de factor boven de vloer niet.** De regel maakt
de task makkelijker voor iedereen — random verdubbelt mee. Wat er wél bij komt:
`klaar_rate` van 0,004 naar 0,67, en de verspilling verdwijnt.

Bij de eerste zet is er praktisch één cel beschikbaar, dus de enige fout die
overblijft is de **richting** — en die is meteen fataal: wijst de belt verkeerd,
dan loopt de keten dood en bestaat er geen geldige zet meer.

### Waar hij op vastloopt

De curve is afgevlakt (helling −0,012 per 1M tegen +0,108 zonder instroom), dus
méér steps helpen hier niet. De reden:

| kist t.o.v. drill | aandeel | scoort |
|---|---|---|
| zelfde rij (rechte lijn) | 12,7 % | **89,2 %** |
| 1 rij verschil | 21,5 % | 66,4 % |
| 2 rijen | 19,5 % | 45,0 % |
| 3 rijen | 13,5 % | 34,8 % |
| 4 rijen of meer | 24,8 % | 12–22 % |

**De policy heeft "bouw naar rechts" geleerd, niet "bouw naar de kist".** Een
rechte lijn lukt bijna altijd; elke bocht is een gok.

### De volgende ingreep volgt hieruit

De agent ziet de chest wél als entiteitstype, maar niets in de observatie zegt
*dit is je doel*. `sim.doel_afstand` bestaat al, is per wereld gevuld, en wordt
nu uitsluitend voor de transport-bonus gebruikt — nooit aan de agent getoond.
Dat is de tweede helft van Koens voorstel van 2026-08-09 en het sluit precies
aan op deze meting.

Kosten: `n_channels` gaat van 20 naar 21 en dat **breekt elk bestaand
checkpoint**; migratie zoals bij coal (`migrate.py`, nieuw kanaal op
gewicht nul).

### Bijvangst: een fout in `_keten()`

Het verticale stuk werd teruggegeven op oplopend rijnummer. Ligt de kist bóven
de drill, dan is dat de omgekeerde stroomrichting, en bouwde `ScriptedAgent`
van doel naar bron. Dat viel nooit op omdat het eindresultaat gelijk is — met
de instroomregel liep de helft van de werelden erop vast. Nu in stroomvolgorde,
bewaakt door `test_instroom_houdt_de_scripted_oplossing_haalbaar`.

---

## F42 — Ablatie: de maskers doen het werk, de transport-bonus schaadt

> **Te kort gemeten (F45).** Alle vijf condities kregen 1M steps = 1952
> gradient-stappen; D4 bleek op 3M door te groeien van 3,06x naar 4,80x.
> De volgorde van de ingrepen kan kloppen, de niveaus niet.

**2026-08-09** · C.002, 1M steps, seed 0, koud, allemaal **mét doelkanaal**
(v5, 21 kanalen). Koens vraag: als we de eindlocatie meegeven, zijn de andere
ingrepen van vandaag dan nog nodig?

| conditie | score | vloer | ×vloer | entropie | `klaar` | helling/1M |
|---|---|---|---|---|---|---|
| D1 kaal | 0,0532 | 0,0344 | 1,55× | 5,13 | 0,04 | +0,037 |
| D2 +dyn_masker | 0,0664 | 0,0369 | 1,80× | 4,69 | 0,03 | +0,053 |
| D3 +frontier | 0,1843 | 0,0750 | 2,46× | 3,24 | 0,01 | +0,067 |
| **D4 +instroom** | 0,4592 | 0,1501 | **3,06×** | 0,55 | **0,94** | **+0,135** |
| D5 +transport 0,3 | 0,4373 | 0,1501 | 2,91× | 0,30 | 0,54 | +0,087 |
| *zonder doelkanaal (F41)* | *0,4377* | *0,1501* | *2,92×* | *0,38* | *0,67* | *−0,012* |

**Ja, de maskers zijn nodig.** Het doelkanaal alléén (D1) geeft 1,55× — niet
meer dan B.005 op het oude masker haalde. Elke maskerstap voegt toe, en
`instroom` is de grootste sprong: 2,46× → 3,06×.

**Nee, de transport-bonus niet meer.** D4 tegen D5 verschilt in precies één
variabele en de bonus **kost** 0,15× en een derde van de `klaar_rate`
(0,94 → 0,54). Hypothese: doelkanaal en transport-bonus dragen dezelfde
informatie, en de bonus beloont *bewegen* waar het doel *aankomen* is.
Niet los getoetst.

### Het doelkanaal werkt precies waar de diagnose zei

Greedy, 512 werelden, seed 4242, naar verticale afstand tussen drill en kist:

| rijverschil | aandeel | zonder doelkanaal | **met** |
|---|---|---|---|
| 0 (rechte lijn) | 12,7 % | 89,2 % | **98,5 %** |
| 1 | 21,5 % | 66,4 % | **87,3 %** |
| 2 | 19,5 % | 45,0 % | 37,0 % |
| 3 | 13,5 % | 34,8 % | 39,1 % |
| 4 | 10,4 % | 13,2 % | **37,7 %** |
| 5 | 8,2 % | 11,9 % | **33,3 %** |
| 6 | 6,2 % | 21,9 % | **31,2 %** |

Bij een rechte lijn was het doel niet nodig; bij een verre bocht wel. Daar
bijna een verdrievoudiging. Totaal 43,4 % → 53,3 %, en de belts per episode
van 10,2 naar 8,0. (Rijverschil 2 gaat omlaag — één seed, dus dat kan ruis
zijn.)

> **Let op bij het lezen van D5 tegen F41.** Beide 2,9×, wat suggereert dat het
> doelkanaal niets doet. Dat is de verkeerde vergelijking: in béide staat de
> transport-bonus aan, en die maskeert het effect. Zonder bonus (D4) is het
> verschil er wel.

### D4 is nog niet uitgeleerd

Helling +0,135 per 1M over het laatste kwart, tegen −0,012 voor de run van
F41. Die was afgevlakt; deze niet. **Hier helpen meer steps wél** — de eerste
conditie vandaag waarvoor dat geldt.

### Bijvangst: kanalen bij naam

Drie tests wezen het uitvoerkanaal aan als `n_channels - 1`. Toen het
doelkanaal erachter kwam keken ze stil naar de verkeerde kaart. Nu
`k_beurt` / `k_uitvoer` / `k_doel`. Dezelfde klasse fout als bij het masker
(F38, F40): een positie-afhankelijkheid die pas breekt als er iets bijkomt.

---

## F43 — De conv-head is perfect binnen zijn receptieve veld en blind erbuiten

> **Te kort gemeten (F45).** De conv-koppen kregen 1952 gradient-stappen
> en werden afgezet tegen een Linear die zelf nog niet klaar was. Wat een
> conv-kop op 3M doet is niet gemeten.

**2026-08-09** · C.002, 1M steps, seed 0, koud, `--dyn-masker --frontier
--instroom --klaar-bonus 3.0`. Alleen de actor gewijzigd; de critic blijft
`Linear(9216 → 1)`. Vergelijkingspunt D4 (F42).

| | D4 Linear-head | **E1 conv-head** |
|---|---|---|
| actor-parameters | 19.927.154 | **8.640** (2306× kleiner) |
| `frac_nonzero` | 0,4592 | 0,3005 |
| boven vloer (0,1501) | **3,06×** | 2,00× |
| entropie | 0,55 | 0,58 |
| `klaar_rate` | 0,94 | **1,00** |
| helling laatste kwart | +0,135/1M | +0,006/1M |

Volgens de vooraf vastgelegde drempels valt 2,00× in "onder 3,1× → de head is
het niet". **Maar dat is de verkeerde conclusie**, en de uitsplitsing laat
zien waarom.

### Een muur, geen helling

Greedy, 512 werelden, seed 4242, naar verticale afstand drill–kist:

| rijverschil | aandeel | Linear | **conv** |
|---|---|---|---|
| 0 | 12,7 % | 98,5 % | **100,0 %** |
| 1 | 21,5 % | 87,3 % | **100,0 %** |
| 2 | 19,5 % | 37,0 % | **0,0 %** |
| 3 | 13,5 % | 39,1 % | **0,0 %** |
| 4 | 10,4 % | 37,7 % | **0,0 %** |
| 5–7 | 20,5 % | 16–33 % | **0,0 %** |

**Binnen bereik is de conv-head perfect en beter dan de Linear; erbuiten scoort
hij exact nul.** Geen degradatie maar een harde grens — de handtekening van een
receptief veld:

```
body:         Conv3x3 -> 3,  Conv3x3 -> 5
actor_ruimte: + Conv3x3 -> 7x7 rond elke cel
Linear-head:  alle 144 cellen tegelijk
```

Wat buiten die 7×7 ligt bestaat voor de conv-kop niet. De `Linear(9216 →
2162)` ziet het hele bord — precies de eigenschap die we als verspilling
zagen.

> De exacte grens is niet nagerekend: waarom de muur bij afstand 2 valt en niet
> bij 3 hangt af van waar de ketenkop staat als de richting beslist wordt.
> Het patroon (exact 0,0 % vanaf 2) is scherp genoeg om structureel te zijn.

### Wat dit betekent

**De gewichtsdeling wérkt** — 100 % tegen 87 % waar beide kunnen zien, met
2306× minder parameters, en `klaar_rate` 1,00. De hypothese dat de Linear-kop
per cel opnieuw moet leren wat een gat is, klopt.

> **De verklaring hieronder is met F44 weerlegd.** Het receptieve veld is
> *niet* de oorzaak: bereik 9 en 17 geven exact dezelfde 34,2 % en dezelfde
> muur op dezelfde plek. Laat staan als voorbeeld van een plausibele
> hypothese die de meting niet overleefde.

~~Maar de kop moet ook globaal kunnen kijken. Voor deze taak is "waar staat de
kist" niet lokaal af te leiden; het doelkanaal helpt alleen als de kop het kan
zíen. Volgende stap is een kop die beide heeft.~~

**Dit blijft hoe dan ook staan:** de conv-head werkt op elk bord. Vastgelegd in
`test_conv_head_werkt_op_elk_bord_met_dezelfde_gewichten` — 8×8-gewichten
laden op 12×12, alles past behalve de critic.

---

## F44 — Niet het receptieve veld: de conv-head kán het, PPO vindt het niet

> **Te kort gemeten (F45)** voor het RL-deel. De gedragskloning aan het
> eind blijft wel staan: die traint supervised tot convergentie.

**2026-08-09** · C.002, 1M steps, seed 0, koud, verder identiek aan D4.
Alleen het bereik van de actor-head verschilt.

| run | bereik | params (actor) | score | ×vloer | helling/1M |
|---|---|---|---|---|---|
| D4 Linear | heel bord | 19,9M | 0,4592 | **3,06×** | +0,135 |
| E1 conv | 3 | 8.640 | 0,3005 | 2,00× | +0,006 |
| E2 conv `(2,4)` | 9 | 82.511 | 0,3057 | 2,04× | −0,041 |
| E3 conv `(2,4,8)` | 17 | 119.439 | 0,3037 | 2,02× | −0,044 |

**Het bereik maakt niets uit.** Sterker: de drie conv-varianten scoren tot op
de procent hetzelfde en hebben dezelfde muur op dezelfde plek:

| rijverschil | D4 | E1 (3) | E2 (9) | E3 (17) |
|---|---|---|---|---|
| 0–1 | 87–99 % | **100 %** | **100 %** | **100 %** |
| 2 en verder | 16–39 % | **0,0 %** | **0,0 %** | **0,0 %** |
| totaal | 53,3 % | 34,2 % | 34,2 % | 34,2 % |

Drie architecturen met bereik 3, 9 en 17 die identiek leren, sluit het
receptieve veld uit. **F43's verklaring is hiermee weerlegd.**

### Gedragskloning scheidt capaciteit van exploratie

De scripted agent laten spelen, `(observatie → actie)` vastleggen, en beide
koppen daar supervised op trainen. Dat haalt exploratie volledig uit de
vergelijking — het antwoord staat in de data. 49.152 paren, 30 epochs:

| kop | params | accuracy | afstand 0–1 | **afstand 2+** |
|---|---|---|---|---|
| Linear | 19.951.730 | 100,0 % | 100,0 % | 100,0 % |
| conv bereik 3 | 33.361 | 98,6 % | 98,8 % | **98,4 %** |
| conv bereik 9 | 107.217 | 100,0 % | 100,0 % | **100,0 %** |
| conv bereik 17 | 144.145 | 100,0 % | 100,0 % | **100,0 %** |

**De conv-head kan de juiste policy exact representeren**, ook op afstand 2+,
en zelfs met bereik 3 (98,4 %). Het is geen capaciteitsprobleem en geen
zichtprobleem. **PPO vindt de oplossing niet die het netwerk moeiteloos kan
uitdrukken.**

### Hypothese, niet gemeten

Gewichtsdeling maakt het lokale optimum stabieler. Elke gradient-stap
verandert het gedrag op álle cellen tegelijk; werkt "rechtdoor bouwen" op
34 % van de werelden, dan is elke afwijking daar schadelijk en duwt de
gradient terug. De Linear-kop kan op cel X iets nieuws leren zonder cel Y te
verstoren, en zo geval voor geval bijleren.

Als dat klopt is het een exploratieprobleem, en dan zijn er twee ingangen die
allebei nog te meten zijn: meer entropie (hogere `ent_coef`) om uit het
optimum te komen, of een warme start vanaf gedragskloning zodat PPO niet zelf
hoeft te vinden wat het netwerk al kan.

### Wat hoe dan ook blijft staan

De conv-head werkt op elk bord — 8×8-gewichten laden op 12×12, alles past
behalve de critic. Voor alles wat groter is dan dit speelbord is dat geen
detail maar een voorwaarde, ongeacht deze uitkomst.

---

## F45 — Alle runs van 2026-08-09 waren te kort; 3M geeft 4,80× waar 1M 3,06× gaf

**2026-08-09** · C.002, seed 0, `--resume` van D4 naar 3M totaal. Verder
identiek: `--dyn-masker --frontier --instroom --klaar-bonus 3.0`.

| stap | ×vloer | entropie | `klaar` | lr |
|---|---|---|---|---|
| 1,0M (= einde D4) | 3,03× | 0,55 | 0,95 | 1,67e-4 |
| 1,6M | 4,02× | 0,50 | 0,96 | 1,16e-4 |
| 2,4M | 4,64× | 0,46 | 0,98 | 4,7e-5 |
| 2,9M | **5,14×** | 0,43 | 0,98 | 1,3e-5 |
| **eind (3M)** | **4,80×** | 0,45 | 0,97 | 8,3e-7 |

`frac_nonzero` 0,4592 → **0,7202**. Per venster: 3,65× → 4,29× → 4,71×.
Helling over de laatste 400k: **+0,285× per 1M** — nog altijd stijgend.

### Waarom dit alle conclusies van die dag raakt

Een run van 1M env-steps is **1952 gradient-stappen**:

```
batch      = 512 envs x 16 beurten = 8.192
iteraties  = 1.000.000 / 8.192     = 122
updates    = 122 x 4 epochs x 4 minibatches = 1.952
```

Een standaard CleanRL-run op Atari doet er ~39.000. Elf hypotheses zijn die
dag getest met 1952 stappen elk, en na elke test is een oordeel geveld. Dat
D4 aan het eind nog +0,135/1M steeg stond in F42 — en is genegeerd ten gunste
van de volgende hypothese.

**Wat hierdoor op losse schroeven staat:**

- **F42** (ablatie D1–D5): alle vijf te kort. De volgorde kan kloppen, de
  niveaus niet.
- **F43 / F44** (conv-head): de conv-koppen kregen 1952 stappen en werden
  afgezet tegen een Linear die zelf nog lang niet klaar was. De meting
  "conv 2,0× tegen Linear 3,1×" is juist; de conclusie eruit niet. Wat een
  conv-kop op 3M doet is onbekend.
- **F41** (instroom): idem, al is daar het verschil zo groot dat de richting
  waarschijnlijk standhoudt.

De gedragskloning van F44 blijft wél staan: die traint supervised tot
convergentie en heeft geen last van te weinig PPO-stappen.

### Wat dit niet zegt

Niet dat de andere ingrepen overbodig zijn — D1 (kaal, geen maskers) kreeg
evenveel steps als D4 en bleef op 1,39×. Ook niet dat 3M genoeg is: de curve
stijgt nog, en de lr was aan het eind uitgedoofd (8,3e-7), wat de dip van
5,14× naar 4,80× in de laatste 150k verklaart.

> **Werkafspraak vanaf nu:** een conclusie over leerbaarheid vraagt een run
> die is uitgevlakt, niet één van vaste lengte. Staat er nog helling op het
> laatste kwart, dan is het resultaat een tussenstand.

---

## F46 — Waar de winst van 3M zit: de bochten, en leren waar de vloer nul is

**2026-08-09** · D4-3M tegen D4 op 1M, 1024 werelden, seed 4242, greedy.
`python scripts/c002_per_afstand.py --run <map> --vergelijk <map>`

Uitgesplitst naar verticale afstand tussen drill-uitvoer en kist. Ligt de kist
op dezelfde rij, dan is het een rechte lijn; anders moet de keten een bocht
maken. `frac_nonzero` is hier een telling — een wereld produceert of niet — en
de klaar-bonus telt niet mee.

| rijen | aandeel | random | scripted | **D4-3M** | D4-1M |
|---|---|---|---|---|---|
| 0 | 13,3 % | 46,3 % | 100 % | 98,5 % | 97,8 % |
| 1 | 19,3 % | 35,9 % | 100 % | 97,0 % | 87,9 % |
| 2 | 17,9 % | 16,4 % | 100 % | **76,0 %** | 42,6 % |
| 3 | 14,8 % | 3,3 % | 100 % | **69,1 %** | 35,5 % |
| 4 | 11,1 % | 0,9 % | 100 % | **61,4 %** | 35,1 % |
| 5 | 9,4 % | **0,0 %** | 100 % | **65,6 %** | 38,5 % |
| 6 | 6,2 % | 1,6 % | 100 % | 51,6 % | 26,6 % |
| 7 | 5,3 % | **0,0 %** | 100 % | 53,7 % | 24,1 % |
| 8 | 2,6 % | 0,0 % | 100 % | 25,9 % | 11,1 % |
| **totaal** | | 16,7 % | 100 % | **75,4 %** | 53,6 % |

**De kloof recht-tegen-bocht is gehalveerd**: +62,7 % op 1M, +33,9 % op 3M.
Daar zit vrijwel de hele winst — bij 4 rijen van 35 % naar 61 %, bij 5 rijen
van 39 % naar 66 %. Rechte lijnen waren al bijna perfect en konden niet veel
beter.

Ook zuiniger geworden: `klaar_rate` 77,1 % → 90,7 %, belts gelegd 8,0 → 6,7
(scripted heeft er 4,9 nodig).

### Leren waar de vloer exact nul is

Bij 5 en 7 rijen scoort random **0,0 %** en de policy 65,6 % en 53,7 %. Dat is
precies de situatie die SC2 als onleerbaar-zonder-warme-start beschrijft: geen
reward-variatie, dus geen gradient.

Het werkt hier omdat die werelden **in dezelfde batch zitten als de makkelijke**.
De rechte lijnen leveren het signaal waarmee de bochten worden opgelost — een
impliciet curriculum binnen één task, zonder dat we het hebben ingebouwd.

> Dit is géén SC2: dat vraagt een task waar de vloer over de héle verdeling
> nul is, en hier is de vloer over alle werelden 16,7 %. Maar het nuanceert
> de aanname eronder — een deelverzameling met vloer nul is wél leerbaar
> zolang er iets naast ligt dat wel signaal geeft.

### Wat overblijft

8 rijen verschil staat op 25,9 %, goed voor 2,6 % van de werelden. De helling
op het laatste kwart was nog +0,285×/1M, dus 3M is ook hier geen eindpunt.

---

## F47 — De conv-head loopt vast op 2,0×, en budget lost dat niet op

**2026-08-09** · C.002, 3M steps, seed 0, koud, verder identiek aan D4-3M.
De herkansing na F45: met `--total-steps 3000000` daalt de lr driemaal zo
langzaam, dus dit is geen budgetknop maar een ander hyperparameter-schema.

| kop | 1M | 3M | winst | helling einde |
|---|---|---|---|---|
| **Linear** | 3,06× | **4,80×** | +1,74× | +0,396/1M |
| **conv** | 2,00× | **2,04×** | **+0,04×** | +0,045/1M |

De conv-head piekte op 2,19× rond 1,65M en zakte daarna. Drie keer het budget
en een driemaal tragere lr-afbouw veranderen niets.

### Dezelfde muur, na drie miljoen steps

| rijen | aandeel | random | **conv 3M** | Linear 3M |
|---|---|---|---|---|
| 0 | 13,3 % | 46,3 % | **100,0 %** | 98,5 % |
| 1 | 19,3 % | 35,9 % | **100,0 %** | 97,0 % |
| 2 | 17,9 % | 16,4 % | **0,0 %** | 76,0 % |
| 3–8 | 49,4 % | 0–3 % | **0,0 %** | 26–69 % |
| totaal | | 16,7 % | 32,6 % | 75,4 % |

Kloof recht-tegen-bocht: **+100,0 %** voor de conv, +33,9 % voor de Linear.
`klaar_rate` 21,8 % tegen 90,7 %.

### De verklaring is nu sluitend

Vier dingen zijn nu uitgesloten:

| | uitgesloten door |
|---|---|
| te weinig budget | dit resultaat: 3M verandert niets |
| te klein receptief veld | F44: bereik 3, 9 en 17 geven identiek 34,2 % |
| te weinig capaciteit | F44: gedragskloning haalt 100 % op afstand 2+ |
| lr-schema te snel uitgedoofd | dit resultaat: 3× trager, zelfde uitkomst |

**Wat overblijft is de optimalisatie.** De conv-head kán de juiste policy
uitdrukken en PPO vindt hem niet, ook niet met vijf keer zoveel
gradient-stappen als F45 als ondergrens aanwees.

Hypothese, nog niet getoetst: met gedeelde gewichten verandert elke
gradient-stap het gedrag op álle cellen tegelijk. "Rechtdoor plus één bocht"
werkt op 32 % van de werelden, en om bochten te leren moet de policy daar
eerst slechter worden — die kosten vallen meteen, de opbrengst pas veel later.
De Linear-kop kan op cel X bijleren zonder cel Y te verstoren en hoeft die
tussenstap niet te maken.

### Wat dit betekent voor bordonafhankelijkheid

De reden om de conv-head te willen blijft staan: hij werkt op elk bord, de
Linear-kop niet. Maar hij is met PPO-vanaf-nul niet te trainen op deze taak.
De route die daar wél op wijst is **gedragskloning als warme start** — F44
laat zien dat de kop de policy dan wel oppikt (100 % accuracy), en PPO hoeft
daarna alleen te verbeteren in plaats van te vinden. Nog niet gemeten.

---

## F48 — De conv-head lost G.001 volledig op: de taakopzet was het probleem

**2026-08-09** · G.001, 1M steps, seed 0, koud, `--dyn-masker --frontier
--instroom --klaar-bonus 3.0 --conv-head`. Start van de G-ladder.

| | C.002 (niet-lokaal) | **G.001 (lokaal)** |
|---|---|---|
| conv-head | 2,04× (32,6 % van plafond) | **11,98× (100 %)** |
| Linear-head | 4,80× (75,4 %) | niet gedraaid |

**De conv-head haalt het plafond**, met 8.640 parameters in de actor tegen
19,9M voor de Linear. Bereikt rond 556k steps; het budgetprotocol gaf daarna
+0,002× over de laatste twee vensters — uitgeconvergeerd.

### Per richting, en zonder verspilling

| richting | aandeel | random | policy | klaar-beurt | belts |
|---|---|---|---|---|---|
| noord | 25,9 % | 6,8 % | **100,0 %** | 4,00 | 3,00 |
| oost | 26,4 % | 7,8 % | **100,0 %** | 4,00 | 3,00 |
| zuid | 22,4 % | 9,8 % | **100,0 %** | 4,00 | 3,00 |
| west | 25,3 % | 8,7 % | **100,0 %** | 4,00 | 3,00 |

Exact drie belts — het minimum — en klaar op beurt vier, de vroegst mogelijke.
Geen enkele verspilde zet, in geen enkele richting.

### Wat dit omkeert

F47 concludeerde dat de conv-head vastloopt op 2,0× en dat budget, bereik,
capaciteit en lr-schema dat niet oplossen. Dat klopt allemaal — **voor een
niet-lokale taak**. C.002 zet de kist willekeurig op het bord en vraagt "bouw
ernaartoe"; om te weten welke kant je op moet, moet je het hele bord zien, en
dat kan een conv-kop per constructie niet.

Die niet-lokaliteit is een eigenschap van onze opzet, niet van Factorio. Daar
kies je zelf waar de kist komt. Zet het doel op vaste korte afstand en de
beperking verdwijnt volledig.

**Rotatie-equivariantie bleek niet nodig.** Een convolutie is translatie- maar
niet rotatie-equivariant, dus vier richtingen zijn vier patronen om te leren
— en dat lukt zonder augmentatie of canonicalisatie, met een gelijk resultaat
per richting.

### Waarom dit meer is dan een score

De Linear-kop schaalt kwadratisch met het bord: 19,9M parameters op 12×12,
319M op 24×24, 5,1 miljard op 48×48. Een echte Factorio-kaart is duizenden
tegels breed. De conv-kop kost 8.640 parameters **ongeacht bordgrootte**, en
`test_conv_head_werkt_op_elk_bord_met_dezelfde_gewichten` legt vast dat de
gewichten overdraagbaar zijn.

### Voorwaarde: `instroom` is hier geen optimalisatie

| conditie | vloer | acties/beurt |
|---|---|---|
| kaal | **0,0000** | 576 |
| dyn + frontier | **0,0000** | 72 |
| + instroom | 0,0863 | 2,1 |

Zonder `instroom` is de random vloer exact nul en is er geen gradient (F3).
Op deze task is die vlag dus een voorwaarde en geen keuze.

---

## F49 — Op G.002 is één seed niet genoeg: 75 % en 100 % op dezelfde opzet

**2026-08-09** · G.002 (afstand 4), 1M steps, `--dyn-masker --frontier
--instroom --klaar-bonus 3.0 --conv-head`. Twee seeds, verder identiek.

| seed | totaal | noord | oost | zuid | west |
|---|---|---|---|---|---|
| 0 | 74,7 % | 100 % | 100 % | 100 % | **0,0 %** |
| 1 | **100,0 %** | 100 % | 100 % | 100 % | **100 %** |
| 2 | 77,6 % | 100 % | 100 % | **0,0 %** | 100 % |

**Mediaan 77,6 %, gemiddeld 84,1 % ± 11,3 %.** Twee van de drie seeds laten
één richting volledig vallen, en **welke richting dat is verschilt per seed**
— west bij seed 0, zuid bij seed 2. Dat sluit een systematische fout in de
encoding of de geometrie uit. Verlengen hielp niet: seed 0 kreeg er 2M bij (G002-r2) en ging van
75,0 % naar 75,3 %, met een entropie van 0,02 — volledig vastgelopen.

### Waarom de spreiding hier zo groot is

De uitkomst is per richting bijna binair: je leert hem of niet. Met vier
richtingen kan de score in de praktijk maar vijf waarden aannemen — 0, 25, 50,
75 of 100 %. Eén seed die één richting mist scheelt meteen 25 procentpunt.

Dat is dezelfde val als bij B.002, waar `frac_nonzero` over vijf gatposities
ook een telling was en geen schaal (zie `scripts/b002_per_gat.py`).

> **De meetregel "één seed volstaat" geldt niet op de G-ladder.** Op C.002
> gaven twee identieke runs 0,4377 en 0,4373 — daar is de score fijnkorrelig
> genoeg. Hier is hij dat niet, en een gemiddelde over te weinig seeds leest
> als een structureel tekort terwijl het een verloren muntworp is.

### Wat hierdoor NIET aan de hand is

Alle drie de verdachten zijn uitgesloten:

| verdachte | uitgesloten door |
|---|---|
| de taak is kapot in het westen | scripted haalt 100 % in alle vier de richtingen, bij afstand 3, 4 én 6 |
| de opzettabel is scheef | exact 30 opzetten per richting bij afstand 4 (40 bij 3, 10 bij 6) |
| rotatie-equivariantie | seed 1 leert alle vier de richtingen met dezelfde architectuur |

**Canonicaliseren of augmenteren is dus niet nodig.** Rotatie-augmentatie zou
hier sowieso niets doen: de richting wordt uniform getrokken, dus de data is
al gebalanceerd over alle vier de oriëntaties.

Wat overblijft is een lokaal optimum waar seed 0 in valt en seed 1 niet —
hetzelfde mechanisme als bij de conv-head op C.002 (F47), maar daar viel élke
seed erin en hier niet.

---

## F50 — Transfer op G.003: warm 100 %, koud 26 % — het sterkste transferbewijs tot nu toe

**2026-08-09** · G.003 (afstand 6), 1M steps, seed 1, `--dyn-masker --frontier
--instroom --klaar-bonus 3.0 --conv-head`. Warm via
`--init` vanaf G.002-seed1; koud is dezelfde run zonder die vlag.

| | vloer | eind | % plafond | entropie |
|---|---|---|---|---|
| **warm** | 0,0051 | 0,9998 | **100,0 %** | 0,04 |
| **koud** | 0,0051 | 0,2410 | **24,1 %** | 0,73 |

Per richting, greedy op 2048 werelden:

| | totaal | noord | oost | zuid | west | belts |
|---|---|---|---|---|---|---|
| warm | **100 %** | 100 % | 100 % | 100 % | 100 % | 6,00 |
| koud | 25,9 % | **100 %** | 0 % | 0 % | 0 % | 3,13 |

**Koud leert precies één richting.** Warm brengt alle vier mee en legt exact
zes belts — het minimum, geen enkele verspilde zet.

### De koude run had 80k steps lang geen enkel signaal

`frac_nonzero` stond de eerste 80.000 steps op **exact 0,0 %**: in geen van de
512 werelden per batch kwam ook maar één erts aan. Geen reward-variatie, geen
gradient — precies de klif van F13. Pas daarna vond hij één richting en bleef
daarop steken.

De warme run stond bij de **eerste meting** (6.144 steps) al op 95,7 %. De
policy kende de vorm van de taak; alleen de langere keten moest erbij.

### De ladder in één beeld

| task | afstand | vloer | plafond | resultaat |
|---|---|---|---|---|
| G.001 | 3 | 0,0863 | 11,6× | 100 % (koud) |
| G.002 | 4 | 0,0247 | 40,5× | 100 % (koud, seed 1) |
| G.003 | 6 | 0,0051 | 195× | **100 % warm** · 26 % koud |

Drie tredes, één conv-head van 8.640 parameters in de actor, elk 1M steps. Wat
de Linear-head op C.002 in 3M niet lukte.

### Is dit SC2?

**Nee, maar het scheelt weinig.** SC2 vraagt een task waar de random vloer
*exact* nul is; hier is hij 0,0051. De facto had de koude run 80k steps lang
niets, maar "bijna nul" is niet "nul", en dat onderscheid is precies waarom
SC2 zo scherp geformuleerd staat.

Wat er wél staat: op een task met een vloer van een half procent haalt een
warme start het plafond en een koude start een kwart daarvan. Dat is de
kernaanname van het curriculum — geleerd gedrag draagt over — voor het eerst
gemeten met een duidelijk verschil.

> **Voorbehoud: één seed.** F49 liet dezelfde dag zien dat de spreiding op
> deze ladder 25 procentpunt kan zijn, want een gemiste richting is meteen een
> kwart. Drie seeds per conditie zijn nodig voordat dit meer is dan een
> aanwijzing.

---

## F51 — H.001: de warme start is hier een LAST, niet een voorsprong

**2026-08-09** · H.001 (offset −1/0/+1, vier richtingen), 1M steps, seed 1,
`--dyn-masker --frontier --instroom --klaar-bonus 3.0 --conv-head`. Warm via
`--init` vanaf G.003-warm; koud is dezelfde run zonder die vlag. Vloer 0,0647.

| | eind | % plafond | entropie eind | protocol |
|---|---|---|---|---|
| **koud** | 0,4539 | **45,4 %** | 0,69 | +3,87 pp (groeit) |
| warm | 0,3926 | 39,3 % | **0,20** | +0,43 pp (vlak) |

**Koud wint.** Dat is het omgekeerde van G.003, waar warm 100 % haalde en
koud 26 % (F50).

### Waar het verschil zit: alleen in de bochten

Greedy, 2048 werelden, per patroon:

| | off −1 | off 0 | off +1 | | off −1 | off 0 | off +1 |
|---|---|---|---|---|---|---|---|
| | **koud** | | | | **warm** | | |
| noord | 100 % | 100 % | 100 % | | 0 % | 100 % | 0 % |
| oost | 0 % | 100 % | 100 % | | 0 % | 100 % | 100 % |
| zuid | 0 % | 100 % | 0 % | | 0 % | 100 % | 0 % |
| west | 0 % | 100 % | 0 % | | 0 % | 100 % | 0 % |
| **totaal** | 26 % | **100 %** | 52 % | | **0 %** | **100 %** | 27 % |

| | offset 0 | bochten (±1) |
|---|---|---|
| koud | 100 % | **39,3 %** |
| warm | 100 % | **14,0 %** |

Beide beheersen de rechte lijn volledig — dat is wat de warme policy meebracht
en wat de koude er als eerste bij leert. Het verschil zit uitsluitend in de
bochten, en daar is warm ruim twee keer slechter. Offset −1 staat bij warm op
**exact 0 % in alle vier de richtingen**.

### Het mechanisme: warm start met entropie 0,04

De G.003-policy is volledig geconvergeerd (entropie 0,04) en begint dus
zonder exploratie. Bij de eerste meting staat hij al op 35,2 % — alle offset-0
werelden — en in 1M steps komt daar 3 procentpunt bij. De koude run start op
2,9 % met entropie 1,43 en klimt naar 45,4 %.

**Een geconvergeerde policy heeft geen entropie meer om een nieuwe vorm mee te
vinden.** Dat is precies het scenario dat H-LADDER.md §5 als "regel B"
beschreef: de prior "bouw rechtdoor in de drillrichting" moet afgebroken
worden, en dat kost meer dan hem opbouwen.

### Wat dit zegt over transfer

De twee resultaten samen zijn niet tegenstrijdig maar complementair:

| overgang | wat verandert | warm |
|---|---|---|
| G.002 → G.003 | dezelfde vorm, langer | **+74 pp** (F50) |
| G.003 → H.001 | **andere vorm** | **−6 pp** |

**Transfer werkt binnen een vorm en werkt tegen bij een nieuwe vorm.** Dat
nuanceert de curriculum-aanname zonder hem te weerleggen: een warme start is
geen gratis voorsprong maar een gerichte prior, en die helpt alleen als de
volgende taak in dezelfde richting ligt.

### Uitgewerkt tot stagnatie — de kloof wordt groter

De cijfers hierboven zijn van 1M steps. Beide condities zijn daarna volgens
het budgetprotocol doorgetrokken:

| | 1M | 2M | 4M | 5M | 6M | protocol eind |
|---|---|---|---|---|---|---|
| **koud** | 45,4 % | — | 64,8 % | — | **69,3 %** | +2,82 pp (groeit nog) |
| **warm** | 39,3 % | 45,2 % | — | **48,7 %** | — | +0,60 pp (bijna vlak) |

Per patroon op de eindcheckpoints (greedy, 2048 werelden):

| | offset 0 | bochten (±1) | totaal |
|---|---|---|---|
| koud 6M | 100 % | **64,9 %** (5 van 8 patronen) | **76,7 %** |
| warm 5M | 100 % | **26,8 %** (2 van 8) | 51,4 % |

**Het verschil groeit van 6 naar 21 procentpunt.** Koud stijgt nog, warm is
gestagneerd met een entropie die op 0,18 blijft steken tegen 0,51 voor koud.

### Correctie op de verklaring hierboven

Tussentijds leek het lr-schema de hele verklaring: de warme run stond op 1M
vrijwel stil (+0,43 pp) en groeide na een `--resume` ineens met +3,83 pp,
puur omdat het schema over het nieuwe totaal opnieuw anneal en de lr terug
omhoog sprong. Dat verklaart de eerste ronde, **maar niet het eindbeeld** —
met dezelfde behandeling komt warm niet verder dan 48,7 % waar koud op 69,3 %
zit en doorgroeit.

Wat overblijft is dat de warme policy structureel minder exploreert: zijn
entropie komt in vijf miljoen steps niet boven 0,20 uit. De prior is dus geen
kwestie van stapgrootte maar van een verdeling die te scherp staat om een
nieuwe vorm te vinden.

### Voorbehouden

- **Eén seed.** F49 liet zien dat de spreiding op deze ladder groot is; twee
  extra seeds per conditie staan gepland. Het patroon is wel consistent over
  vier rondes en groeit mee met het budget, wat een muntworp onwaarschijnlijk
  maakt.
- **`--resume` en "warm versus koud" lopen door elkaar.** Beide condities zijn
  via resumes uitgewerkt, en elke resume zet de lr opnieuw aan. Een run van
  6M in één keer is dus niet hetzelfde als 1M + 3M + 2M. Route genoteerd bij
  elke run.

---

## F52 — H.001 is een exploratieprobleem, en de "moeilijke richting" bestaat niet

**2026-08-10/11** · verwerking van `REVIEW-2026-08-10-H-ladder.md`. Alle
metingen op H.001 met `--dyn-masker --frontier --instroom --klaar-bonus 3.0`.

### De task is niet het probleem: de vloer is vlak

Random vloer per patroon, 512 envs × 40 episodes = 20 480 werelden:

| | offset −1 | offset 0 | offset +1 | rij |
|---|---|---|---|---|
| noord | 5,35 % | 7,86 % | 5,39 % | 6,25 % |
| oost | 6,07 % | 9,96 % | 5,87 % | 7,30 % |
| zuid | 5,59 % | 8,72 % | 4,88 % | 6,40 % |
| west | 6,34 % | 8,84 % | 6,82 % | 7,34 % |
| **kolom** | **5,84 %** | **8,83 %** | **5,75 %** | **6,83 %** |

Spreiding 5,35–9,96 %, de bochten onderling binnen 1,5 procentpunt.
`ScriptedAgent` haalt **100,00 % op alle twaalf**, ook mét alle maskers.
**Geen bereikbaarheidsprobleem** — dat todo-punt is hiermee gesloten.

### Het is ook geen representatieprobleem: de BC-probe haalt 100 %

Supervised trainen op scripted-trajecten haalt exploratie volledig uit de
vergelijking. 16 384 paren, 30 epochs:

| bereik | dilations | blinde zetten | accuracy | per patroon |
|---|---|---|---|---|
| 3 | `[]` | **27 %** | **100,00 %** | 12 × 100 % |
| 9 | `(2, 4)` | 0 % | 100,00 % | 12 × 100 % |

"Blinde zetten" = het aandeel scripted zetten waarvan de doelkist verder ligt
dan `bereik()`. Het netwerk reproduceert de policy exact, **óók blind op ruim
een kwart van de zetten**. Op H.001 kan dat ook: de blindheid zit op beurt 0,
en daar is de juiste zet voor alle twaalf patronen dezelfde (rechtdoor; de
scripted agent buigt pas later af).

**Dus: PPO vindt niet wat het netwerk moeiteloos kan uitdrukken.**

### Waarom dat regime zo onvergeeflijk is

Met `instroom` aan is de verdeling van geldige bouwacties **strikt binair**:
elke wereld heeft er 4 of 0, nooit iets ertussen. De gemiddelden per beurt
(4,00 → 3,10 → 2,38 → …) zijn puur de mengverhouding van levende en dode
werelden.

| beurt | % werelden met 0 bouwacties (random) |
|---|---|
| 1 | 22,4 % |
| 2 | 40,6 % |
| 3 | 60,0 % |
| 7 | 92,5 % |

Een verkeerd gedraaide belt is **onomkeerbaar**: de kop schuift mee tot hij
tegen de rand loopt en dan is de episode voorbij. Wie op beurt 1 vastloopt
scoort in 0,00 % van de gevallen. De hele task is dus een 4-aire boom van
diepte 4 met de beloning uitsluitend aan het eind — precies het regime waarin
een policy met lage entropie een niet-gevonden pad nooit meer vindt.

### De "moeilijke richting" is een artefact

F51 constateerde dat geen van beide policies een bocht naar het **noorden**
kon maken, en dat leek structureel. Met `--head-dilations 2 4` (bereik 9,
verder identiek) valt een **andere** as weg:

| | bereik 3 (6M) | bereik 9 (1M) |
|---|---|---|
| bocht naar noord | 0 van 2 | **1 van 2** |
| offset −1 geleerd | 2 van 4 | **3 van 4** |
| offset +1 geleerd | **3 van 4** | **0 van 4** |
| totaal | 69,3 % | 56,6 % (op 1/6 van het budget) |

**Verander de architectuur en er verdwijnt een andere deelverzameling.** Dat
sluit "een absolute richting is moeilijker" uit; wat er gebeurt is dat de
policy zich op een willekeurig deel vastzet en de rest nooit meer vindt.

> De voorspelling die op 2026-08-09 vooraf werd vastgelegd — *"missen seed 0
> en 2 óók de noordbochten, dan is het structureel"* — is hiermee achterhaald
> vóór hij getoetst werd. De as is niet de richting.

### Wat dit betekent voor de volgorde

Canonicalisatie en C4-equivariantie (review §4.4) richten zich op
rotatiesymmetrie, en die is hiermee **niet** de bottleneck. Hetzelfde geldt
voor extra observatiekanalen: start én doel zitten al in de observatie
(`env.py` `k_uitvoer` en `k_doel`). Wat overblijft is exploratie: entropie,
demonstraties, of een task die herstel toelaat.

---

## F53 — H.001 volledig opgelost met `ent_coef 0,10`; het plafond van 9/12 was exploratie

**2026-08-11** · H.001, 1M steps, seed 1, `--dyn-masker --frontier --instroom
--klaar-bonus 3.0 --conv-head --n-envs 128 --budget 5`. Eén variabele:
`--ent-coef`.

| ent_coef | eind | geleerd | verloren | nooit gevonden | `klaar` |
|---|---|---|---|---|---|
| 0,01 | 74,2 % | 9/12 | 2 | 1 | 0,75 |
| 0,03 | 82,0 % | 10/12 | 2 | 0 | 0,89 |
| 0,05 | 82,2 % | 10/12 | 2 | 0 | 0,90 |
| **0,10** | **99,2 %** | **12/12** | **0** | **0** | **0,99** |

Onafhankelijk geverifieerd met `scripts/h001_per_richting.py`, greedy op
10 240 werelden: **100,0 % op elk van de twaalf patronen.**

### Wat het plafond van 9/12 werkelijk was

Zes eerdere condities bleven op 9/12 staan, ongeacht gradient-stappen
(3 904 → 24 992), receptief veld (bereik 3 of 9) of batchgrootte. Dat leek
een structurele grens.

Per-patroon-logging liet zien dat elk patroon ooit gevonden werd en dat er
drie weer wegzakten — W−1 van 75 % naar onder 10 % in **1 920 steps**, terwijl
de lr nog vrijwel maximaal was. Daaruit is toen "interferentie, geen
exploratie" geconcludeerd, en dat was **te snel**.

Meer entropie helpt namelijk aan beide kanten:

| | 0,01 → 0,03 | 0,05 → 0,10 |
|---|---|---|
| nooit gevonden | 1 → 0 | 0 → 0 |
| verloren | 2 → 2 | **2 → 0** |

De eerste sprong lost het vinden op, de tweede het **vasthouden**. Een breder
blijvende policy herontdekt een ingestort patroon voordat hij zich vastzet.

> **Het tegenintuïtieve getal:** bij `ent_coef 0,10` is de eind-entropie
> *lager* (0,07) dan bij 0,05 (0,13). Meer entropie-bonus geeft dus geen
> vagere policy — hij exploreert langer, vindt alles, en convergeert dán
> scherp op een oplossing die compleet is in plaats van scherp op een
> deelverzameling.

### Wat hiermee vervalt

- **De adaptieve herweging** (focus-run) was ontworpen tegen het vasthouden.
  Niet meer nodig op H.001; bewaren voor als het op H.002 terugkomt.
- **Herstel toelaten** (verwijder-actie, kosten per zet) richtte zich op
  onomkeerbaarheid. Dat was al niet de oorzaak — alle patronen wérden gevonden
  — en nu is het probleem weg. Blijft een goed idee voor realisme, geen
  prioriteit voor leerbaarheid.
- **C4-equivariantie** stond genoteerd als de structurele remedie tegen het
  verliezen van oriëntaties. Met 12/12 is er niets te repareren.

### Open

`ent_coef 0,10` is 10× de CleanRL-default en tien keer wat hier tot vandaag
gebruikt is. Of dat een eigenschap is van deze task — een 4-aire boom van
diepte 4 met sparse reward — of van de hele ladder, is niet gemeten. Eén seed
per punt; F49 blijft gelden.

---

## F54 — De conv-head lost een volledig vrije taak op: I.001 op 99,1 %

**2026-08-11** · I.001 (drill en kist willekeurig, vier richtingen), 3M steps,
seed 1, warm vanaf `H6-warm-richting`. `--dyn-masker --frontier --instroom
--klaar-bonus 3.0 --conv-head --n-envs 128 --ent-coef 0.10 --budget 19
--anneal-over 3000000`.

Dit is waar de hele G/H-omweg voor bedoeld was. **De enige architectuur die
met de bordgrootte meeschaalt verslaat de architectuur die dat niet doet, op
een taak zonder enige parametrisering van ons.**

| | vloer | % van plafond |
|---|---|---|
| C.002, conv-head (F47) | 0,1501 | 30,0 % |
| C.002, Linear-head (F45) | 0,1501 | 72,0 % |
| **I.001, conv-head** | 0,0361 | **98,0 %** |

Onafhankelijk geverifieerd, greedy op 4096 werelden: **99,1 %**.

> Percentage van plafond en niet ×vloer: de vloeren verschillen per taak
> (0,15 tegen 0,036), dus `17,6×` en `4,8×` zijn onvergelijkbaar. In dezelfde
> maat is het 98 % tegen 72 %.

### Het houdt stand over de hele verdeling

| windrichting | noord | oost | zuid | west |
|---|---|---|---|---|
| | 99,7 % | 98,2 % | 99,2 % | 99,1 % |

| Manhattan drill–kist | 4–5 | 6–8 | 9–11 | **12–29** |
|---|---|---|---|---|
| | 98,7 % | 98,5 % | 99,6 % | **100,0 %** |

**De verste kisten gaan het best.** Dat is het omgekeerde van wat een
receptief veld van 3 tegels voorspelt, en het sterkste bewijs dat de
richtingkanalen doen waarvoor ze bedoeld zijn: de richting is vooraf
uitgerekend in plaats van dat het netwerk hem over zeventien tegels moet
integreren. Bereik 17 hielp op C.002 niet (F47) — een feature wel.

6,6 belts gelegd tegen 6,4 nodig: vrijwel geen verspilling.

### Wat de taak is

Drill met ertsveld willekeurig op het bord, uitvoertegel van de rand af, kist
op een willekeurige vrije cel met Manhattan ≥ 4, alle vier de windrichtingen
uniform. 37 960 opzetten in de tabel, exact 9 490 per richting.

`ScriptedAgent` haalt **100,0 %** via BFS. Een L-vorm zou 98,8 % dekken — de
gevallen waar de kist achter de drill ligt vragen een omweg. Zonder plafond is
elke score betekenisloos, dus dat is vooraf geverifieerd.

### Wat dit kostte

| | H.001 (budget 5) | I.001 (budget 19) |
|---|---|---|
| gradient-stappen per 1M | 24 992 | 6 576 |
| routelengte | 3–4 belts | 2–18 |

Volledige vrijheid kost een factor vier aan updates. Dat het tóch lukt, met
19 728 gradient-stappen in totaal, maakt het resultaat sterker en niet
zwakker.

### Voorbehouden

- **Eén seed.** F49 blijft gelden.
- **Warm gestart** vanaf een policy die H.001 op afstand 6 beheerste. Wat een
  koude start doet is niet gemeten; op deze vloer (0,036) is dat een reële
  vraag, want F50 en F54 laten allebei zien dat warm binnen dezelfde vorm veel
  scheelt.
- De richtingkanalen zijn hier **niet los getoetst**. Op H.001 afstand 6 gaven
  ze koud +7,8 procentpunt (25,5 → 33,3 %) en warm niets. Dat ze op I.001
  dragen is aannemelijk maar niet gemeten.

---

## F55 — De richtingkanalen los getoetst: +50,7 pp warm, niets koud

**2026-08-11** · I.001 / I.003 op 12x12, 500k steps, seed 1, `--n-envs 128
--ent-coef 0.10 --conv-head --dyn-masker --frontier --instroom --klaar-bonus
3.0 --anneal-over 3000000`. I.003 is I.001 met `k_doel_dy`/`k_doel_dx` op nul
-- zelfde wereld, zelfde netwerkvorm, zelfde aantal parameters.

Dit sluit het derde voorbehoud van F54 ("de richtingkanalen zijn hier niet
los getoetst"). Alle vier de cellen zijn `frac_nonzero` uit de rollout rond
step 500k, zodat de referentie (die daar geen eval heeft) meedoet:

| | mét pijlen | zonder pijlen | verschil |
|---|---|---|---|
| **warm** | 0,8984 | 0,3906 | **+50,7 pp** |
| **koud** | 0,1172 | 0,0859 | +3,1 pp |

Vloer 0,0361, plafond 1,0000.

### Het scherpste getal staat bij iteratie 1

Vóór er één gradient-stap op de task is gezet -- dus puur wat het
H.001-checkpoint meebrengt:

| | mét pijlen | zonder pijlen |
|---|---|---|
| iteratie 1 | **0,5000** | **0,2344** |

**De helft van de overdraagbare prestatie zit in die twee kanalen.** Daarna
leert de policy zonder pijlen wel bij (0,234 -> 0,391 over 500k), maar hij
haalt de referentie niet in.

### De koude tak zegt niets, en dat was voorspelbaar

Budget 19 x `n_envs` 128 geeft 205 iteraties, dus 3 290 gradient-stappen --
precies het regime dat F45 als te kort ontmaskerde. Beide koude runs liggen
vlak boven de vloer en `greedy` draait de volgorde zelfs om (0,1387 zonder
pijlen tegen 0,1338 mét). Op één seed en deze lengte is dat ruis.

### Wat dit NIET meet

De warme meting is *"een policy die op pijlen vertrouwde, krijgt ze
afgenomen"*. Dat is een sterker effect dan *"nooit gehad"*. De koude tak zou
dat tweede moeten beantwoorden en is daarvoor te kort. Of een policy die
vanaf nul zonder pijlen leert er uiteindelijk komt, is open.

Runs: `2026-08-11-1542-I003-warm-geen-pijlen`, `-1537-I001-koud-met-pijlen`,
`-1533-I003-koud-geen-pijlen`, referentie `-1409-I001-warm-3M`.

---

## F56 — Waarom ze werken: de critic ziet het bord, de actie-logit niet

**2026-08-11** · Interventiemeting op het checkpoint van F55
(`I003-warm-geen-pijlen`, seed 1). Reproduceerbaar met
`python scripts/ziet_de_logit_het_doel.py experiments/runs/<map> --seed 1`.

De aanleiding was een terechte tegenwerping: de kist STAAT in de observatie,
dus het netwerk weet waar hij is -- waarom helpt een richtingkanaal dan nog?
**Omdat weten en kunnen gebruiken twee verschillende plekken zijn in hetzelfde
netwerk.**

Geen formule maar een interventie: de kist in de observatie verplaatsen en
kijken wat er beweegt. Gemeten aan de 12 bouw-logits van de uitvoertegel:

| kist verplaatst naar afstand | max \|dlogit\| | \|dvalue\| |
|---|---|---|
| 4 tot 10 tegels | **0,000e+00** | 1,2 - 5,0 |
| 2 tegels (binnen bereik) | 3,075 | 7,76 |

Die nul is geen afronding maar bit-identiek. Met de pijlen aan reageert
dezelfde logit op élke verplaatsing: 3,45 op afstand 9, 7,67 op 6, 11,09 op
4, 19,90 op 8 -- niet monotoon in afstand, want het signaal is een richting
en geen nabijheid.

### De verklaring zit in de architectuur, niet in de training

- **De critic** is `Linear` over de volledige geflatte body (`ppo.py:117`) en
  ziet alle 144 cellen. Vandaar dat `|dvalue|` altijd meebeweegt.
- **De actor** is bij `--conv-head` één `Conv2d(64, 15, 3, padding=1)`. De
  logits van cel (y,x) volgen uit een venster van `receptief_veld()` rond die
  cel en uit niets anders. Zonder dilations is dat 7x7, dus bereik 3.
- Er loopt **geen pad** van de critic terug naar de ruimtelijke feature-map.
  Ze zijn parallel, niet in serie. De critic stuurt de actor alleen via de
  advantage -- een leersignaal achteraf, geen invoer.

### Hoe vaak dat bijt op I.001

Gemeten over 4096 werelden: de kist ligt in **85,1 %** van de opzetten buiten
bereik 3 van de logit op de uitvoertegel. Manhattan drill-kist: mediaan 8,
max 19.

De richtingkanalen heffen die afhankelijkheid op omdat ze in *elke* cel staan
ingevuld: ze leggen de kistpositie binnen het venster van iedere logit,
ongeacht bordgrootte. Dat is dezelfde conclusie als F54 ("de verste kisten
gaan het best"), nu langs een onafhankelijke weg.

> **Geldt alleen voor de conv-kop.** De `Linear` actor ziet per logit het hele
> bord; daar zijn de pijlen overbodig. De ruil is 19,9M parameters tegen 8 640
> en een net dat aan 12x12 vastzit (F58).

---

## F57 — I.002 gebouwd: twee ketens, plafond 100 %, vloer 0,0017

**2026-08-11** · I.002 = I.001 met een furnace ertussen: erts -> plaat. Drill,
furnace en kist elk vrij op het bord, alle vier de richtingen. De agent legt
TWEE ketens (drill->furnace, furnace->kist) en de kist telt PLATEN.

| | frac_nonzero |
|---|---|
| random, met masker | **0,0017** |
| warm 500k, greedy | 0,1709 |
| warm 500k, sampled | 0,0654 |
| `ScriptedAgent` | **1,0000** (3 seeds, alle vier de richtingen, 20,4 platen) |

De vloer is twintig keer dunner dan op I.001 (0,036). Dat is inherent: een
halve oplossing scoort exact nul, want alleen platen tellen. Met
`transport_bonus` op 0 is er onderweg geen dicht signaal.

### Twee stille fouten, allebei van dezelfde soort

De coal-bron en de kist-inserter mochten op de **uitvoertegel van de drill**
landen, waar `_plaats()` ze overschreef met de voorgebouwde belt. Niets
illegaals in de simulator, geen foutmelding, en de render zag er goed uit --
de scripted agent bleef alleen de rest van zijn beurten dezelfde onmogelijke
cel proberen. Zichtbaar als 98,0 % in plaats van 100 %. Vervangen door één
centrale overlapcontrole in `_i2_opzet()`.

> Zonder de verplichte plafondmeting vooraf was dit een trainingsresultaat van
> "de agent haalt 98 %" geworden, met een taak die 2 % van de tijd onoplosbaar
> is.

### Waarom de routes begrensd zijn op 8

`_instroom()` erkent alleen een belt (`sim.front`) en een drill (`sim.uit`)
als bron -- **een inserter geeft geen instroom**. Daarom is de eerste belt van
BEIDE routes voorgebouwd; zonder dat heeft de agent onder `--instroom` geen
enkele geldige zet om route 2 te beginnen.

En zonder bovengrens lopen de twee routes samen op tot 51 belts. Budget 52 bij
`n_envs` 128 laat 2 400 gradient-stappen per 1M over, tegen 24 992 op H.001 --
dan bezwijkt de taak aan het aantal updates en niet aan de architectuur. Met
`max_route 8` is het 4-14 belts, budget 15, 8 320 stappen per 1M.

Run: `2026-08-11-1505-I002-warm`. De verlenging naar 2M is op 562k afgebroken.

---

## F58 — De conv-head maakt checkpoints 460x kleiner, en dat is de hele actor

**2026-08-11** · Geteld op de bestanden zelf in
`\192.168.0.175\home\sim_telemetry_dataactosim\checkpoints`.

| | Linear-kop (`D5-alles`) | conv-kop (`E1-convhead`) |
|---|---|---|
| parameters | **19 960 947** | **42 578** |
| bestandsgrootte | 228,44 MB | 0,50 MB |
| `body.0.weight` | (32, 21, 3, 3) | (32, 21, 3, 3) |
| `body.2.weight` | (64, 32, 3, 3) | (64, 32, 3, 3) |
| de actor | `actor.weight` (2162, 9216) = 19 924 992 | `actor_ruimte.weight` (15, 64, 3, 3) = **8 640** |
| `critic.weight` | (1, 9216) | (1, 9216) |

**Eén laag is 99,8 % van alles.** De `Linear` actor had voor elk van de 2 162
acties een gewicht naar elk van de 9 216 features; de conv-actor heeft één
3x3-kernel per (type, richting), gedeeld over alle 144 cellen.

De grens is scherp: alles tot `2026-08-09-1229-D5-alles` is 45-228 MB, alles
vanaf `2026-08-09-1304-E1-convhead` is 0,50-0,51 MB. Dilations zitten
ertussenin: 1,35 MB bij `2 4`, 1,77 MB bij `2 4 8`.

Geen dataverlies: `model`, `optimizer`, `ppo_config`, `seed`, `steps_done`,
`task` en `init` staan er onveranderd in (en vanaf 2026-08-11 ook
`anneal_over`). `body.0` groeide van 21 naar 23 invoerkanalen -- dat zijn de
twee richtingkanalen van F55.

Dit is niet alleen schijfruimte. De conv-kop werkt op **elk** bord; een
`Linear` actor van (2162, 9216) zit aan 12x12 vastgeklonken, en opschalen naar
64x64 (fase 4) zou daar een compleet nieuw netwerk zijn.

---

## Meetregels

- Elke meting hier is reproduceerbaar met het commando dat erbij staat.
- Seed altijd vermelden. Hardware vermelden bij performance-metingen.
- Een meting die niet reproduceert wordt niet stilletjes overschreven —
  je zet de nieuwe eronder met datum en hardware, en noteert het verschil.
- Negatieve resultaten horen hier net zo goed thuis als positieve.

---

*Last Updated: 2026-08-07*
