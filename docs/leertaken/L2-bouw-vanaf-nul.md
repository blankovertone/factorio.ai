# L2 — Bouw vanaf nul

**Status:** trede 1 tot 4 goedgekeurd door Koen (2027-01-01) en gebouwd: het script haalt 900 van 900 (F94).
Trainen en trede 5 nog niet goedgekeurd. Stap 4A van de todo (DEC-33), met een
aanloop naar 4B.

## Doel

De AI krijgt een opdracht, een ore patch en een chest. Ze bouwt zelf alles ertussen. In L1 leerde
ze wat ontbreekt; hier moet ze weten **waarom** iets nodig is: platen vragen om een furnace, erts niet.

Zelfde velden van 32×32, producten, acties en test als L1.

## Wat we al weten (F91, F92)

| Alleen ore en chest | Script | Netwerk 1, nooit geoefend |
|---|---|---|
| Ore, coal, stone | 20 van 20 | 19 van 20 |
| Platen | 20 van 20 | 0 van 20, het vergeet meestal de furnace |

Koen bouwde 21 tot en met 25 voor met één drill, en 27 tot 89 platen per minuut.

## Opbouw

| Trede | Wat staat er nog | Nieuw |
|---|---|---|
| 1 | De keten zonder twee of drie onderdelen naast elkaar | meer dan één stuk kiezen |
| 2 | Enkel de drill en de chest | route en furnace zelf bepalen |
| 3 | Enkel de ore en de chest | ook de plaats van de drill |
| 4 | Zoals 3, met hindernissen van L1 (bomen, water, assemblers) | route én hindernis |
| 5 | Zoals 3, met een gevraagd aantal per minuut: 30, 45 of 60 | rekenen: meerdere drills, furnaces en inserters |

Trede 1 tot 4 kan het script waarschijnlijk met kleine aanpassingen. **Trede 5 vraagt een nieuw
script** dat op één belt verzamelt en verdeelt. Ze begint pas als 1 tot 4 gehaald zijn, en
Koen keurt ze dan apart goed.

## Regels

- **Bouwen zoals Koen** (DEC-39 tot 43): drill volledig op erts, korte undergrounds, weinig
  bochten, geen inserter tussen belts
- **Furnace vlak achter de drill of bij de chest:** allebei goed, even duur (F94)
- **Recepten (DEC-32):** de AI ziet al hoeveel stappen iets van het product af is. Volstaat dat niet
  voor de furnace, dan tonen we haar ook welk gebouw de stap doet. Eén wijziging per keer
- **Beloning** zoals L1. Nieuw gebouwd kost materiaal, ook voor wat je niet anders kan. Zo wint de
  zuinige lijn, en slagen blijft altijd meer waard dan niets doen
- **Trede 5:** geslaagd als het gevraagde aantal echt toekomt. Niet meer belonen voor meer, anders
  zet ze het veld vol

## Meten

- Eerst vollopen, dan tellen. Opgespaarde platen tellen niet mee (Koen, oefening 27)
- Altijd naast willekeurig en script, 3 seeds, op velden die ze nooit zag

| Toets | Grens |
|---|---|
| Alle opdrachten samen | minstens 95% van het script |
| Platen apart, en erts apart | minstens 90% |
| L1 opnieuw | mag per fout hoogstens 5% van de velden verliezen |

De laatste toets staat erbij omdat een netwerk iets kan vergeten als het iets nieuws leert.

Eén trede meten, met script, willekeurig en niets doen: `python -m tasks.build measure --step 3`
(met `--network <model>` speelt een netwerk mee). In de code zijn trede 1 tot 4 van L2 de stappen
6 tot 9, omdat L1 de nummers 1 tot 5 al gebruikt. Code: `tasks/from_nothing.py`.

## Hoe ze het leert

1. Script en willekeurig meten, per trede
2. Netwerk 1 gaat verder met trainen: het script speelt voor, daarna speelt het netwerk en
   verbetert het script. L1 blijft in de oefenstof
3. Koens opnames zijn de vergelijking: bouwt ze dezelfde lijn, of een goede andere?

Het commando: `python -m learn.nothing --base <runs>/l1-rules --seeds 0`, met `--plan` enkel het
plan en de tijd. Het kiest het model dat het meeste van L2 bouwt, tenzij dat bij een fout van L1
meer dan 5% verliest. Platen en erts staan apart in het verslag.

## Wat deze taak niet leert

Materiaal verzamelen, coal aanvoeren met een belt, of de chest zelf een plaats geven.
Coal en machines komen nog uit het niets.
