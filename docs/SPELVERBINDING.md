# De verbinding met Factorio

`Python (Windows) → RCON → Lua in de Factorio-server (Ubuntu)`

| Bestand | Taak |
|---|---|
| `game/rcon.py` | berichten sturen en ontvangen |
| `game/server.py`, `server.sh` | servers starten en stoppen in Ubuntu |
| `game/wereld.py`, `game/lua/` | bouwen, tijd laten lopen, toestand lezen |
| `game/ketens.py` | de basisketens als script, zonder AI |
| `game/kijk.py` | server waarop Koen meekijkt |
| `game/meet.py` | snelheid meten |

## Gebruik

```powershell
.\.venv-x64\Scripts\python.exe -m game.kijk start         # server + drie ketens
.\.venv-x64\Scripts\python.exe -m game.kijk toeschouwer   # vrije camera
.\.venv-x64\Scripts\python.exe -m game.kijk bouw          # opnieuw bouwen
.\.venv-x64\Scripts\python.exe -m game.kijk kaarten       # tien echte kaarten
.\.venv-x64\Scripts\python.exe -m game.kijk ga 3          # toeschouwers naar kaart 3
.\.venv-x64\Scripts\python.exe -m game.kijk rondleiding   # alle kaarten na elkaar
.\.venv-x64\Scripts\python.exe -m game.kijk stop
.\.venv-x64\Scripts\python.exe -m pytest                  # alle tests
```

Inloggen: Factorio 1.1.110 → Multiplayer → Connect to address →
`localhost:34197`.

## Afspraken

- **Posities** zijn tegels in een bouwveld van 32×32. (0, 0) is linksboven, en
  een entiteit staat op haar tegel linksboven
- **Richting** is waar iets naartoe gaat, ook bij een inserter. Factorio zelf
  draait dat bij inserters om
- **Een mislukte actie geeft een reden:** `bezet`, `geen erts`,
  `buiten het veld`, `past niet`, `leeg`, `onbekend`, `geblokkeerd`
- **De tijd staat stil** tot je `wacht(ticks)` vraagt. Zo geven dezelfde acties
  hetzelfde resultaat
- **Kaarten:** `Wereld(rcon)` is een plat grasveld, `Wereld.kaart(rcon, 3)` een
  echte Factorio-kaart van 64×64 rond het dichtste ijzererts. `terrein()` geeft
  wat vrij is en waar erts ligt
- **Elke start begint met een schone wereld**
- **Servers** hebben elk een eigen map in `~/factorio-ai/<naam>`, een eigen
  poort en elke start een nieuw wachtwoord. Ze luisteren alleen op deze pc

## Bewust nog vereenvoudigd

Machines, coal en ertsvelden komen uit het niets, en er is geen speler die
moet lopen. Dat verdwijnt stap voor stap, zie todo stap 5.
