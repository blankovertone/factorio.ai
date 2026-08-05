# Meetresultaten

**Bron voor:** alle getallen over doorvoer, baselines en trainingsresultaten.
Andere documenten verwijzen hiernaar en kopiëren geen cijfers.

Format per meting: wat, hoe gemeten, uitkomst, wat het betekent.

---

## F1 — Simulator klopt op het happy path

**2026-08-05** · `python scripts/demo.py`

Handmatig gebouwde keten drill → belt(5) → inserter → furnace → inserter →
chest, 10×12 grid, 1200 ticks.

```
. : D > > > o > → F → C
tick=1200  chest={2: 35}
```

35 platen. Met `furnace_ticks=32` is de theoretische bovengrens
1200/32 ≈ 37; het verschil is opstartlatentie (drill 30 ticks + belt-transit
+ inserter-swings). **Betekenis:** de keten drill → belt → inserter →
machine → inserter → chest werkt end-to-end. Dat is de minimumcheck vóór
elke training.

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

**2026-08-05** · `python scripts/baselines.py` · 512 envs × 12 episodes,
seed 0, 12×12 grid

| taak | kans dat random scoort | gemiddeld | max |
|---|---|---|---|
| `t1_gap` — één ontbrekende belt-tegel | **0,309 %** | 0,08 | 27 |
| `t2_belt` — hele belt zelf leggen | **0,016 %** | 0,01 | 31 |
| `t3_smelt` — furnace + inserters bouwen | **0 %** | 0 | 0 |
| `t4_scratch` — leeg grid | **0 %** | 0 | 0 |

**Betekenis — dit stuurt het hele plan.** PPO leert uit variatie in reward.
Is de reward altijd nul, dan is de gradient nul en leert het per definitie
niets: niet met een andere learning rate, niet met langer draaien, niet met
een groter netwerk. Rechtstreeks op t4 trainen is kansloos.

De 0,31 % op t1 is wél genoeg om uit te leren: bij 512 parallelle envs zie
je gemiddeld ~1,6 scorende episodes per batch, dus elke batch heeft signaal.

Daarmee ligt de volgorde vast: **t1 → t2 → t3 → t4**, elke keer met de
policy van de vorige taak als startgewichten. Zie [DEC-01](../.context/decisions.md).

Let op de `max`-kolom: 27 en 31 items op t1/t2. Als random per ongeluk de
juiste tegel raakt, produceert de keten daarna gewoon volop. Het probleem is
puur de kans om er te komen, niet de reward-schaal daarna.

---

## F4 — Simulator-invarianten vastgelegd

**2026-08-05** · `python -m pytest` · 39 tests, allemaal groen

23 tests op `sim.py`, 16 op `env.py` + de curriculum-taken. Twee daarvan
zijn het vermelden waard omdat ze eerder aannames waren:

- **Samenvloeiende belts** leveren precies één verplaatsing op, en
  deterministisch: de laagste vlakke bron-index wint. Dat is nu vastgelegd
  gedrag, geen implementatietoeval.
- **t1 is aantoonbaar oplosbaar**: één belt op (7,5) plaatsen levert in
  alle envs productie op. Dat is de env-kant van F3 — als een agent t1
  niet leert, ligt het niet aan de taak.

**Betekenis:** de simulator kan nu niet meer stil regresseren. Dat is de
voorwaarde om trainingsresultaten überhaupt te kunnen vertrouwen.

---

## F5 — Trainingsresultaten

| run | taak | stappen | seeds | frac_nonzero | gem. items | vs baseline | map |
|---|---|---|---|---|---|---|---|
| 2026-08-05 | `t1_gap` | 500k | 0,1,2 | **1,000 ± 0,000** | 52,3 | random 0,0034 · scripted 1,000 / 26 | `2026-08-05-t1_gap` |
| 2026-08-05 | `t1_gap` | 50k | 0 | 0,996 | 26,8 | smoke — geen claim | `…-t1_gap-smoke` |

### F5.1 — SC1 gehaald: PPO leert t1 over 3 seeds

**2026-08-05** · 512 envs, 500k env-steps per seed, RTX 5080 · commit
`e9c1e06+dirty`

Alle drie de seeds bereiken `frac_nonzero = 1,000` (greedy én sampled),
tegen een random vloer van 0,341 %. Het leermoment — de env-step vanaf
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
in elke wereld identiek. Zie Q9 in `.context/decisions.md`.

---

## F6 — Trainen is haalbaar zonder herschrijving

**2026-08-05** · random policy, volledige env-loop (obs + step + reset) ·
Snapdragon X Elite, laptop

| taak | build_steps | ticks/episode | env-steps/s | 1M env-steps |
|---|---|---|---|---|
| `t1_gap` | 6 | 840 | ~510 | **~32 min** |
| `t3_smelt` | 16 | 1240 | ~1100–1430 | **~12–15 min** |

**Betekenis:** een PPO-run van 2–5M env-steps op t1 is 1–3 uur op deze
laptop, en minder op de trainings-PC. Dat is werkbaar om fase 1 mee te
doen — numba of Rust is nu niet nodig (DEC-08).

Merk op dat t1 **trager** is per env-step dan t3, terwijl t1 de simpelere
taak is. Dat komt door `settle_ticks`: bij 6 bouwstappen is 600 settle-ticks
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

## Meetregels

- Elke meting hier is reproduceerbaar met het commando dat erbij staat.
- Seed altijd vermelden. Hardware vermelden bij performance-metingen.
- Een meting die niet reproduceert wordt niet stilletjes overschreven —
  je zet de nieuwe eronder met datum en hardware, en noteert het verschil.
- Negatieve resultaten horen hier net zo goed thuis als positieve.

---

*Last Updated: 2026-08-05*
