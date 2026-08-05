# Echte spelconstanten — Factorio 1.1

**Status:** ⏳ nog niet ingevuld — fase 4 in [`ROADMAP.md`](ROADMAP.md).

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
2. **FactorioLens / de wiki** — sneller voor losse getallen, maar niet
   versie-vast. Voor een handvol constanten prima, voor de volledige set
   niet.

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
