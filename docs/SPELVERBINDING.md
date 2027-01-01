# De verbinding met Factorio

`Python (Windows) → RCON → Lua in de Factorio-server (Ubuntu)`

| Bestand | Taak |
|---|---|
| `game/rcon.py` | berichten sturen en ontvangen |
| `game/server.py`, `server.sh` | servers starten en stoppen in Ubuntu |
| `game/world.py`, `game/lua/` | bouwen, tijd laten lopen, toestand lezen |
| `game/chains.py` | ketens als script, zonder AI: ore, coal, stone, platen, staal of bricks, met of zonder belt en bocht |
| `game/watch.py` | server waarop Koen meekijkt |
| `game/benchmark.py` | snelheid meten |
| `game/ore_field.py` | een ore-veld volzetten en meten |
| `game/balancers.py` | belt balancers bouwen, en elke balancer n naar m beoordelen |
| `game/rig.py`, `measuring.py` | gratis volle belt, afvoer en stroom, enkel om te meten |
| `game/showcase.py` | ore-velden en balancers tonen op de kijkserver, met gemeten resultaat |

## Gebruik

```powershell
.\.venv-x64\Scripts\python.exe -m game.watch start        # server + veertien ketens
.\.venv-x64\Scripts\python.exe -m game.watch spectate      # vrije camera
.\.venv-x64\Scripts\python.exe -m game.watch build         # opnieuw bouwen
.\.venv-x64\Scripts\python.exe -m game.watch maps          # tien echte kaarten
.\.venv-x64\Scripts\python.exe -m game.watch go 3         # toeschouwers naar kaart 3
.\.venv-x64\Scripts\python.exe -m game.watch tour         # alle kaarten na elkaar
.\.venv-x64\Scripts\python.exe -m game.watch stop
.\.venv-x64\Scripts\python.exe -m tasks.repair measure    # leertaak 1: script en willekeurig
.\.venv-x64\Scripts\python.exe -m tasks.repair measure --product steel-plate   # telkens staal vragen
.\.venv-x64\Scripts\python.exe -m tasks.repair show       # elke fout op de kijkserver
.\.venv-x64\Scripts\python.exe -m game.ore_field layouts  # ore-veld; ook sizes, chests, coal, complete, random
.\.venv-x64\Scripts\python.exe -m game.balancers         # balancers; ook every, jams, random, colours
.\.venv-x64\Scripts\python.exe -m game.showcase build     # ore-veld en balancers op de kijkserver; ook list, go 3, refuel, keep, speed, remove
.\.venv-x64\Scripts\python.exe -m pytest                  # alle tests
```

Inloggen: Factorio 1.1.110 → Multiplayer → Connect to address →
`localhost:34197`.

## Afspraken

- **Posities** zijn tegels in een bouwveld van 32×32. (0, 0) is linksboven, en
  een entiteit staat op haar tegel linksboven
- **Richting** is waar iets naartoe gaat, ook bij een inserter. Factorio zelf
  draait dat bij inserters om. Een underground belt heeft ook
  `underground="entrance"` of `"exit"`; beide krijgen de rijrichting
- **Plaatsen over iets van onszelf** (DEC-39): dezelfde naam op dezelfde tegels in een andere
  richting draait het, zoals R, en de inhoud blijft. Een belt en een underground-uiteinde vervangen
  elkaar; wat erop lag is weg, zoals bij `remove`, en het andere uiteinde blijft alleen staan. Al de
  rest blijft `occupied`: een chest of furnace, een underground-uiteinde draaien (dat weigert
  het spel ook), en hetzelfde nog eens in dezelfde richting
- **Een splitter** is 2 tegels breed, dwars op de rijrichting. Met
  `input_priority` of `output_priority` (`"left"` of `"right"`, in de rijrichting)
  gaat één kant voor; zonder verdeelt hij gelijk. `state()` toont de voorrang
- **Een mislukte actie geeft een reden**, zoals `occupied`, `no ore`,
  `wrong ore`, `water`, `tree`, `cliff`, `outside the area`, `not accepted` of
  `full`. Bij een chest leegmaken: `no chest` of `nothing in it`. Past maar een deel, dan is `ok` waar, met het echte aantal in `count`
- **De tijd staat stil** vanaf het verbinden, tot je `run(ticks)` vraagt. Zo
  geven dezelfde acties hetzelfde resultaat. Met `as_is=True` blijft alles
  gewoon doorlopen, om mee te kijken
- **Kaarten:** `World(rcon)` is een plat grasveld, `World.map(rcon, 3)` een
  echte Factorio-kaart van 64×64 rond het dichtste
  ijzererts, of een andere soort met `resource=`. `terrain()` geeft
  wat vrij is en waar erts ligt, `ores()` hoeveel, `ground_items()` wat los ligt,
  `produced(item)` hoeveel er al gemaakt is. Een klif is `C`, een boom of rots `T`
- **Een echte kaart is na `clear()` weer als nieuw**, ook het ontgonnen erts en de bomen. Op
  het grasveld gebruik je `reset()`
- **Een stuk echte kaart als oefenveld:** `generated(n)` leest een hele kaart uit,
  `on_land()` geeft een apart veld en `lay(...)` legt er een stuk op, in 7 ms. Kliffen
  passen enkel op het raster van 4×4, dus het veld schuift mee
- **Na een verbindingsfout** moet je opnieuw verbinden
- **Hindernissen:** `remove` haalt ook bomen en rotsen weg, water en kliffen
  niet. Op het grasveld zet `add_obstacle` er zelf een neer; een klif past enkel
  op het raster van 4×4 van het spel (`off the cliff grid`). Een `assembler` is van iemand anders: hij
  staat niet in `state()`, is `B` in `terrain()` en `remove` geeft `not yours`
- **`tiles()`** geeft ook `blocked`: 1 waar nooit iets kan staan, wat het ook is.
  **`links()`** zegt welk gebouw items aan welk doorgeeft, **`raw_material()`** hoeveel
  grondstof iets kost, **`belt_specs()`** snelheid en reikwijdte van een belt, **`recipes()`** wat waarvoor nodig is en wat brandt, en **`run_and_count()`** telt wat inserters ergens uithalen
- **`empty_chest`** maakt een chest leeg zonder ze af te breken
- **Elke start begint met een schone wereld**
- **Staal en splitters (`logistics`) zijn overal al onderzocht.** Zonder `steel-processing` weigert een furnace
  zelfs de iron plates. Elke gewone verbinding zet ze aan, `as_is` niet
- **Servers** hebben elk een eigen map in `~/factorio-ai/<name>`, een eigen
  poort en elke start een nieuw wachtwoord. Ze luisteren alleen op deze pc
- **WSL sluit Ubuntu af als er geen venster mee verbonden is.** Daarom houdt elke
  draaiende server Ubuntu zelf wakker
- **Sneller, voor training:** `Server(..., core=4)` en `World.speed = 10_000`. Nooit
  voor `watch`. De tests draaien standaard zo; `FACTORIO_TEST_CORE=none` zet het uit
- **Breek een testreeks niet hard af** en draai er hoogstens vijf tegelijk; WSL
  kan anders vastlopen (2026-12-31)
- **Twee testreeksen naast elkaar:** geef elke reeks een eigen
  `FACTORIO_TEST_NAME`, `FACTORIO_TEST_GAME_PORT` en `FACTORIO_TEST_RCON_PORT`.
  De test gebruikt ook beide poorten +1

## Bewust nog vereenvoudigd

Machines, coal en ertsvelden komen uit het niets, en er is geen speler die
moet lopen. Dat verdwijnt stap voor stap, zie todo stap 5.
