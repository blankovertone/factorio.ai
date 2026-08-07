# Echte spelconstanten — Factorio 1.1

**Status:** ⏳ grotendeels leeg — fase 4 in [`ROADMAP.md`](ROADMAP.md). Eén
item is alvast ingevuld vanaf de wiki omdat de nakijkronde het nodig had; zie
§Eerste ingevulde waarden.

**Referentieversie: Factorio 1.1** (DEC-07). 2.0/2.1 met Space Age heeft
andere productsamenstellingen maar dezelfde kernmechanica; dat is v2.

**Bron voor:** de mapping van Factorio's `data.raw` naar de constanten in
`factosim.sim.Config`. De code blijft leidend: `Config` is wat er draait,
dit document legt uit waar de getallen vandaan komen.

---

## Waarom pas in fase 4

Realistische constanten veranderen wél de absolute doorvoer, maar niet of
een agent überhaupt leert een keten te bouwen. Ze vervangen dus geen enkele
open vraag uit fase 1 en 2. Ze worden relevant zodra we sim-doorvoer tegen
spel-doorvoer gaan afzetten (fase 3/4).

---

## Hoe kom je aan de data

Twee routes, beide zonder het spel te moeten patchen:

1. **`factorio.exe --dump-data`** — schrijft `script-output/data-raw-dump.json`
   met de volledige `data.raw` na alle mods. Dit is de canonieke route.
2. **De wiki** — `https://wiki.factorio.com/<item_naam>` geeft per item de
   volledige specs in de infobox (grootte, snelheid, verbruik, recept).
   Sneller dan een dump voor losse getallen, maar niet versie-vast: controleer
   dat de pagina 1.1 beschrijft. Voor een handvol constanten prima, voor de
   volledige set niet.

Zet de dump in `data/` (gitignored — hij is groot en het is spel-data).

---

## Wat we nodig hebben

| Config-veld | Nu | `data.raw`-pad | Opmerking |
|---|---|---|---|
| `belt_period` | 8 ticks/tegel | `transport-belt.*.speed` | speed is in tegels/tick als fractie; per tier (yellow/red/blue) |
| `inserter_ticks` | 12 | `inserter.*.rotation_speed` + `extension_speed` | echte swing is een rotatie + extensie, geen vaste tijd |
| `drill_ticks` | 30 | `mining-drill.*.mining_speed` + `resource.*.mining_time` | ticks = 60 · mining_time / mining_speed |
| `furnace_ticks` | 32 | `furnace.*.crafting_speed` + `recipe.*.energy_required` | idem, per recept |
| `assembler_ticks` | 30 | `assembling-machine.*.crafting_speed` | tier-afhankelijk |
| `machine_in_cap` / `machine_out_cap` | 8 | afgeleid van stack size + inserter hand | geen directe 1-op-1 |
| — | — | `*.tile_width` / `tile_height` | groottes; nu allemaal 1×1, nodig voor blueprint-export |

---

## Eerste ingevulde waarden

Niet uit `data.raw` maar van de wiki, dus **niet geijkt**. Ze staan hier omdat
ze tijdens de nakijkronde van [`SPELREGELS.md`](SPELREGELS.md) §10 nodig
bleken; `Config` is nog niet aangepast.

### Electric mining drill — [wiki](https://wiki.factorio.com/electric_mining_drill)

| Spec | Echt spel (1.1) | factosim nu | Verschil |
|---|---|---|---|
| Footprint | 3×3 tegels | 1×1 | N1 / Q10 |
| Mijngebied | 5×5 tegels (1 tegel buiten de footprint) | de eigen tegel | fase 4 |
| Mining speed | 0,5/s (0,25/s voor uranium) | 1 erts / 30 ticks = 2/s | **~4× te snel**, zie N3 |
| Stroom | 90 kW | geen | fase 4 |
| Output | één tegel vóór de machine, op belt / machine / chest | idem (R8) | klopt qua principe |
| Plaatsing | minstens één hoek op erts | hele (enige) tegel op erts | N1 |

Bevestigd (Koen): 2 seconden voor 1 erts, dus 0,5 erts/s = 120 ticks.

### Stone furnace — [wiki](https://wiki.factorio.com/Stone_furnace)

| Spec | Echt spel (1.1) | factosim nu | Verschil |
|---|---|---|---|
| Footprint | 2×2 tegels | 1×1 | Q10 |
| Crafting speed | 1 | — | |
| Doorvoer, ijzerplaat | 0,3125 plaat/s | 1 plaat / 32 ticks = 1,875/s | **6× te snel** |
| Brandstof | 90 kW (burner — hout/kolen/…) | geen | fase 4 |

### Transport belt (yellow) — [wiki](https://wiki.factorio.com/Transport_belt)

De basisgame heeft geel, rood en blauw; dit is de gele. **Vergelijk tegen één
lane**, niet tegen beide: een drill voert uit op één kant van de belt, en een
inserter ook (Koen).

| Spec | Echt spel (1.1) | factosim nu | Verschil |
|---|---|---|---|
| Snelheid | 1,875 tegels/s | 7,5 tegels/s (8 ticks) | 4× sneller |
| Dichtheid, één lane | 4 items/tegel | 1 item/tegel | 4× minder |
| **Doorvoer, één lane** | **7,5 items/s** | **7,5 items/s** | **klopt** |
| Doorvoer, beide lanes | 15 items/s | n.v.t. | 1 lane in de sim |

Dichtheid en snelheid heffen elkaar precies op: `belt_period = 8` klopt al
voor één lane. Wat afwijkt is de buffering — een volgelopen echte lane houdt
4× meer items vast.

### Inserter (basis/geel) — [wiki](https://wiki.factorio.com/Inserter)

De wiki geeft geen items/s, alleen rotatiesnelheid. Afgeleid: een inserter
draait 180° tussen oppakken en afzetten, dus een volledige cyclus is 360°.

| Spec | Echt spel (1.1) | factosim nu |
|---|---|---|
| Rotatiesnelheid | 302°/s | n.v.t. |
| Eén zwaai (180°) | 0,596 s | — |
| Volledige cyclus (360°) | **1,192 s = 71,5 ticks** | 12 ticks |
| Doorvoer | ≈ 0,84 items/s | 5 items/s |
| Footprint | 1×1 | 1×1 ✓ |
| Stroom | 15,1 kW (+ 400 W drain) | geen |

### Assembling machine 1 + iron gear wheel

Bronnen: [assembling machine 1](https://wiki.factorio.com/Assembling_machine_1)
en [iron gear wheel](https://wiki.factorio.com/Iron_gear_wheel). De machinetijd
volgt uit recept ÷ crafting speed.

| Spec | Echt spel (1.1) | factosim nu | Verschil |
|---|---|---|---|
| Recept | 2 ijzerplaten → 1 tandwiel | idem | klopt |
| Recepttijd | 0,5 s | — | |
| Crafting speed (AM1) | 0,5 | — | |
| **Tijd per tandwiel** | **1,0 s = 60 ticks** | 30 ticks | **2× te traag** (zie hieronder) |
| Footprint | 3×3 tegels | 1×1 | Q10 |
| Stroom | 75 kW | geen | fase 4 |

### Groottes — de invoer voor Q10

Alle zes de plaatsbare entiteiten, opgezocht op de wiki (2026-08-07). Dit is
de tabel waar de multi-tile-spec op gebouwd wordt.

| Entiteit | Echt spel (1.1) | factosim nu |
|---|---|---|
| Transport belt | **1×1** | 1×1 ✅ |
| Inserter | **1×1** | 1×1 ✅ |
| Wooden chest | **1×1** | 1×1 ✅ |
| Stone furnace | **2×2** | 1×1 ❌ |
| Electric mining drill | **3×3** | 1×1 ❌ |
| Assembling machine 1 | **3×3** | 1×1 ❌ |

Drie van de zes kloppen dus al. Alleen furnace, drill en assembler moeten
groeien — en die drie hebben **onderling verschillende** groottes, wat
uitlijning zelf onderdeel van het probleem maakt (N7).

De drill heeft daarnaast een mijngebied van 5×5 dat we bewust **niet**
overnemen; zie `SPELREGELS.md` N4.

### De verhoudingen — dit is wat telt

factosim draait **4× sneller dan Factorio, uniform**. Dat is een keuze van
tickrate, geen fout. Genormaliseerd op één belt-tegel:

| Onderdeel | Echt | factosim | Scheef | Zou moeten zijn |
|---|---|---|---|---|
| drill | 3,75 | 3,75 | 1,00× | 30 ticks ✅ |
| belt | 1,00 | 1,00 | 1,00× | 8 ticks ✅ |
| furnace | 6,00 | 4,00 | 1,50× te snel | **48** (nu 32) |
| inserter | 2,24 | 1,50 | 1,49× te snel | **18** (nu 12) |
| assembler | 1,88 | 3,75 | 2,0× te traag | **15** (nu 30) |

**Voorstel voor `Config`:** `furnace_ticks` 32 → 48, `inserter_ticks` 12 → 18,
`assembler_ticks` 30 → 15. Klok ongewijzigd, dus geen verlies aan
trainingssnelheid. Gemeten: scripted t1 blijft 26 erts, t3 zakt van 36 naar 24
platen, en de random baseline `frac_nonzero` blijft exact 0,309 %. De
assembler raakt geen enkele huidige taak — geen daarvan mikt op tandwielen.

Los daarvan, en niet met een constante op te lossen: de **belt-capaciteit**.
Eén drill legt 0,267 items per tegel neer; een echte lane houdt er 4 per tegel
en onze belt 1. Dus 15 drills per echte lane tegen 3,75 bij ons. Bij één drill
is de belt voor 27 % bezet, dus in het huidige curriculum bijt dat nergens.
Zie `SPELREGELS.md` §10 N5.

---

## Het pad naar de raket

Het einddoel is een raketlancering in 1.1 (DEC-06). Dat bepaalt welk deel
van de receptenboom uiteindelijk in de simulator moet. Grofweg, van
onder naar boven:

```
erts -> platen (ijzer, koper, staal)
     -> tandwielen, kabels, circuits (groen -> rood -> blauw)
     -> olie -> plastic, zwavel, smeermiddel, vaste brandstof
     -> science packs (rood, groen, zwart, blauw, paars, geel)
     -> onderzoek -> raketonderdelen -> raketsilo -> lancering
```

Wat daar naast recepten voor nodig is en nu volledig ontbreekt: **stroom**,
**fluids**, **onderzoek**, **bouwkosten/inventaris**, en machines met echte
groottes. Elk daarvan is een eigen stap in fase 4.

Dit is geen taak voor fase 1 of 2 — het staat hier zodat duidelijk is
waar de constanten uiteindelijk voor dienen.

---

## Openstaand

- Welk tier is de default — yellow belt / burner drill / stone furnace, of
  het mid-game spul? Dat verandert de verhoudingen tussen machines flink.
- Belt-mechanica: onze belt houdt 1 item per tegel, het spel 8 in twee
  lanes. `belt_period` opnieuw ijken is niet genoeg om dat te dekken.
- Hoeveel van de receptenboom moet er echt in, en hoeveel kan abstract
  blijven? Een agent die elk circuit los moet leren plaatsen is een ander
  probleem dan een agent die met blokken werkt.

---

*Last Updated: 2026-08-05*
