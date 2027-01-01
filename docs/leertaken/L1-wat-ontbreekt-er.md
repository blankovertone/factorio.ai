# L1 — Wat ontbreekt er?

**Status:** goedgekeurd door Koen op 2026-12-31 (DEC-28). De
oefening en het script zijn gebouwd voor het grasveld (`tasks/`, F72) en voor
echte kaarten (trede 3 en 4).

## Doel

De AI krijgt een opdracht (iron, copper, stone of coal in een
chest, of platen van iron of copper) en een kleine
fabriek die dat niet (meer) levert. Ze moet zien
wat er mis is en het herstellen. Wie een fout herkent en oplost, moet weten
waar elk onderdeel voor dient.

## De fouten

| Groep | Fout | Oplossing | Van |
|---|---|---|---|
| **Richting** | drill wijst de verkeerde kant uit | drill draaien | Koen |
| | belt loopt omgekeerd | belt draaien | Koen |
| | inserter staat omgekeerd | inserter draaien | Koen |
| **Voorraad** | coal is op (drill, furnace of inserter) | coal bijvullen | Koen |
| | erts onder de drill is op | drill verplaatsen naar erts | Koen |
| **Verbinding** | belt stopt te vroeg voor de inserter | belt verlengen | Koen |
| | belt loopt tegen de chest, zonder inserter | inserter ertussen | Koen |
| | inserter staat op de verkeerde plaats | inserter verplaatsen | Koen |
| | gat in de belt | belt aanvullen | Claude |
| **Hindernis** | boom staat in de weg | boom weghalen, of eromheen | Koen |
| | water ligt ertussen | belt eromheen, of underground belt | Koen |
| | klif ligt ertussen | belt eromheen, of underground belt | Koen |
| **Geen fout** | alles werkt al | niets doen | Claude |
| | chest is vol (`chest_full`) | niets doen: het is een buffer, de rest wacht (DEC-40) | Koen |

"Geen fout" zit erbij omdat een AI die altijd iets verandert, niet begrijpt
waarom iets nodig is.

Bij een hindernis stopt de belt ervoor en gaat hij erachter verder. Een boom kan
weg; water en een klif in deze taak niet (landfill en cliff explosives komen
later). De AI moet dus leren wat weg kan en waar ze omheen moet.

Raakt één underground eronderdoor, dan blijft de lijn recht (DEC-41), en staan
beide uiteinden tegen de hindernis (DEC-43). Is ze te breed, dan gaat de belt
eromheen. Het script bouwt eerst wat nieuw is, sluit dan aan, van de chest terug
naar de drill, en ruimt als laatste op (DEC-42). Belt naar belt gaat zonder inserter: het script zet er
enkel een tussen als het anders niet lukt binnen de acties (DEC-39).

## Wat de AI ziet

De opdracht en het bouwveld: machines met richting, inhoud, brandstof en toestand, belts, erts
met hoeveelheid, items op de grond en hindernissen. De naam van de fout krijgt
ze **niet**. De toestand die het spel zelf toont ("no fuel") ziet ze wel, net
als een speler.

## Wat ze kan doen

Plaatsen (met richting), weghalen (ook bomen), vullen, of "klaar" zeggen. Een belt, inserter
of drill opnieuw plaatsen in een andere richting draait hem in één actie, met wat erin zit.
Ook een belt en een underground vervangen elkaar zo (DEC-39). Een chest met inhoud kan niet
weg, want dat zou leegmaken met een omweg zijn. Na "klaar", of na 30 acties, loopt de tijd.

## Beloning

- **Geslaagd:** in de minuut erna komt het gevraagde product **nieuw** in een chest
  terecht. Is de opdracht erts, dan telt erts; is ze platen, dan telt erts niet.
  Anders kan ze de furnace overslaan en toch beloond worden
- **Alleen wat een inserter of drill aflevert telt**, niet wat er al lag of wat
  de AI er zelf in stopt
- **Kleine aftrek per actie**, zodat alles afbreken en opnieuw bouwen niet loont
- **Enkel de chest uit de opdracht telt** (Koen)
- **Minpunten voor verspilling** (Koen): wat er gebouwd wordt kost iets naargelang
  het materiaal, en wat op het einde nutteloos blijft staan kost meer dan het
  opruimen ervan. Zomaar overal iets neerzetten loont dus nooit
- **De getallen:** geslaagd +1, elke actie -0,002, materiaal -0,001 per stuk
  grondstof, elk nutteloos gebouw op het einde -0,015. Enkel wat de AI toevoegt
  kost materiaal, en alleen dat geeft bij weghalen of vervangen iets terug.
  Mislukt? Dan telt de hele fabriek als nutteloos. Slagen is altijd meer waard dan
  mislukken
- **Hoe de lijn eruitziet** (Koen, `tasks/line.py`), enkel bij slagen: elke bocht
  -0,0009, elke tegel waar een underground onderdoor gaat zonder dat het moet -0,004, elke
  tegel zonder erts onder een drill -0,005, of -0,01 als het de enige drill van de lijn is en de
  AI hem zelf zette: die hoort op de plaats met de meeste ore (Koen, 2027-01-01). Onder een hindernis telt het materiaal
  van de underground niet. Zo klein dat een lijn die werkt nooit wordt verbouwd
- **Een volle chest wordt leeggemaakt voor de test**, alsof iemand de items ophaalt.
  Een tweede fout ervoor moet dus wel hersteld zijn
- **Geen beloning voor tussenstappen:** daar kan ze anders op gaan mikken

## Opbouw

1. Eén fout, op het grasveld, nog zonder hindernissen
2. Hindernissen erbij: eerst een boom, dan water en een klif. Ook brede, waar een
   underground belt niet over raakt en de AI eromheen moet. Voor de AI telt dat er
   niet gebouwd kan worden, zodat het later ook voor bv. lava werkt (Koen)
3. Eén fout, op echte kaarten
4. Twee fouten tegelijk
5. Gebouwen van iemand anders in de weg, weer op het grasveld (Koen, 2027-01-01)

Per trede eerst willekeurig en het script meten, dan het script nadoen, dan RL.

### Trede 3: echte kaarten

`generate(seed, step=3)` kiest een echte kaart en zet de keten op een plaats waar
het spel zelf het erts legde. Het veld van 32×32 is een exact stuk van die kaart,
met ook de andere ertsen, bomen, rotsen en water. Kliffen staan uit (DEC-38). Bomen onder de keten
worden gekapt, zoals een speler doet. Fouten, acties, beloning en wat de AI ziet
blijven dezelfde.

- **Hindernissen zijn echt:** de boom stond er al. **Kliffen en water vallen weg:** naast
  het erts ligt bijna nooit smal water (6 van 240 gevallen: 60 kaarten, 4 ertsen), breed
  water met een korte omweg vonden we nooit
- **Weinig weggelaten:** op 9,5% van de drillplaatsen begint geen keten (minder dan 150
  erts 7,7%, twee ertsen door elkaar 1,6%, water of klif 0,2%). Daarna valt nog 1 tot 2%
  af door water of een klif onder de keten, en 4 tot 10% omdat het veld over de rand van de kaart valt
- **Kaarten** (kaart n is Factorio-seed 1000 n) zijn gescheiden per soort seed:

| Seeds | Voor | Kaarten |
|---|---|---|
| tot 1 miljoen | zelf meten | 1-60 |
| 1 tot 3 miljoen | trainen | 1001-1160 |
| 3 miljoen | kiezen tijdens het trainen | 3001-3030 |
| 4 miljoen | de eindtoets | 4001-4060 |

Eenmalig verzamelen: `python -m tasks.lands` (ongeveer 10 minuten, 14 MB in `runs/lands`).
Meten: `python -m tasks.repair measure --step 3`.

### Trede 4: twee fouten tegelijk

`generate(seed, step=4)` zet twee fouten in één keten op een echte kaart, met een
naam als `coal_gone+belt_gap`. Elke fout zit in een ander onderdeel, zodat één
herstelling nooit beide oplost. Zo zijn er 74 combinaties. Niet samen: twee
hindernissen, en een gedraaide drill met erts dat op is (de drill verplaatsen lost beide op).

### Trede 5: gebouwen van iemand anders

Assemblers (3×3) staan in de weg. Ze zijn niet van de AI: `remove` geeft `not yours`.
De AI ziet enkel dat er niets kan staan. Eronder of eromheen is allebei goed.

| Fout | Wat staat er | Oplossing |
|---|---|---|
| `assembler_between` | één, 3 tegels van de belt | underground, of eromheen |
| `assembler_row` | twee naast elkaar, 6 tegels | eromheen |
| `assembler_group` | 2 tot 4 verspringend, geen rechthoek | de helft is te breed om recht onderdoor te gaan; eromheen kan altijd |
| `no_fault` | 1 tot 3 dicht bij de keten | niets doen |

## Wanneer is het gelukt?

| Toets | Voorstel |
|---|---|
| Nieuwe opstellingen en kaarten | minstens 95% van wat het script haalt |
| Elke fout apart | minstens 90%, zodat een zwakke fout niet wegvalt in het gemiddelde |
| "Geen fout" | in minstens 95% van de gevallen niets veranderen |
| Combinatie van twee fouten die nooit samen getraind zijn | rapporteren, nog geen grens |

Telkens 3 seeds, naast willekeurig en script.

## Examenproducten

Staal (twee furnaces na elkaar) en stone bricks (2 stone per brick) komen nooit
vanzelf voor, enkel als je erom vraagt (`--product steel-plate`). De AI traint er
niet op: ze dienen als examen (Koen, 2026-12-31).

| Opdracht | Reistijd | Telling | In de chest en gemaakt | Ore gedolven |
|---|---|---|---|---|
| De zes gewone | 30 s | 1 min | 13 | 13 |
| Staal | 1 min | 2 min | 5 | 25 |
| Stone bricks | 30 s | 1 min | 6 | 13 |

## Wat deze taak niet leert

Zelf een fabriek ontwerpen, materiaal verzamelen of plannen. Dat komt in stap 5.
Coal en machines komen hier nog uit het niets.
