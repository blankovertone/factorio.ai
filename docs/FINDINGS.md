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
(12 cores, ARM64), Python 3.11.9, numpy 2.3.4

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

*Nog geen. Vul aan zodra de eerste PPO-run gedraaid heeft. Elke run krijgt
een regel met: taak, config-hash, seed, stappen, eindresultaat vs baseline,
en een verwijzing naar de map in `experiments/`.*

| run | taak | stappen | frac_nonzero | gem. items | vs baseline | map |
|---|---|---|---|---|---|---|
| — | — | — | — | — | — | — |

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

> ⚠️ Laptop-cijfers. Op de 5080-PC verschuift het knelpunt: de policy-
> forward gaat naar de GPU en de simulator (CPU) wordt de bottleneck.
> Opnieuw meten daar.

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

## Meetregels

- Elke meting hier is reproduceerbaar met het commando dat erbij staat.
- Seed altijd vermelden. Hardware vermelden bij performance-metingen.
- Een meting die niet reproduceert wordt niet stilletjes overschreven —
  je zet de nieuwe eronder met datum en hardware, en noteert het verschil.
- Negatieve resultaten horen hier net zo goed thuis als positieve.

---

*Last Updated: 2026-08-05*
