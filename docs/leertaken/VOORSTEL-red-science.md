# Voorstel — Red science: de eerste grote test

**Status:** voorstel, 2027-01-02. **Nog niet goedgekeurd door Koen.** Er is niets gebouwd.

## Doel

Wij zetten de labs. De AI kijkt welke ore velden er liggen, rekent terug wat een lab nodig heeft en bouwt
alles ertussen. Dat is de eerste keer dat twee lijnen moeten samenwerken.

## Wat vastligt (Koen, DEC-46)

| Wij voorzien | De AI bouwt |
|---|---|
| Labs, met research die blijft lopen | drills, belts, furnaces, assemblers, inserters |
| Stroom, met substations in een vast raster | |
| Coal, in de eerste treden | coal aanvoeren, in de laatste trede |

Nagemeten in het spel: substations om de 18 tegels geven elke tegel stroom, zonder gaten (1.276 van 1.276).
Voor de AI zijn het gebouwen die er al staan, zoals de assemblers in L1.

## Wat één lab nodig heeft

Eén science vraagt 1 copper plate en 1 gear; een gear vraagt 2 iron plates. Uit het spel gelezen, met research van
10 seconden per science, zoals `automation`:

| Per minuut | 1 lab | 5 labs |
|---|---|---|
| Red science | 6 | 30 |
| Assemblers voor science (6 per minuut elk) | 1 | 5 |
| Assemblers voor gears (60 per minuut) | 1 | 1 |
| Iron plates / furnaces (18,75 per minuut) | 12 / 1 | 60 / 4 |
| Copper plates / furnaces | 6 / 1 | 30 / 2 |
| Burner drills voor iron / copper (15 per minuut) | 1 / 1 | 4 / 2 |

Eén lab is dus klein: 2 drills, 2 furnaces en 2 assemblers, plus belts en inserters.

## Opbouw

| Trede | Opdracht | Nieuw |
|---|---|---|
| 1 | Iron plates in een chest → gears in een chest | assembler, en een recept kiezen |
| 2 | Iron ore → gears in een chest | recept over twee stappen |
| 3 | Plates van beide soorten in chests → science in het lab | twee lijnen naar één machine |
| **4** | **Twee ore velden → 1 lab draait door** | **alles samen: de eerste echte red science** |
| 5 | 2 tot 5 labs | verhoudingen: meerdere drills en furnaces |
| 6 | Zoals 4, en zelf coal naar de furnaces | coal en ore samen aanvoeren |

Trede 5 bouwt voort op L2 trede 5 (een gevraagd aantal per minuut). Die moet er dus eerst zijn.

## Meten en belonen

- **Geslaagd:** de labs krijgen minstens 90% van de science die ze aankunnen, geteld nadat alles vol gelopen is
- **Beloning** zoals L1: eerst het doel halen, dan zuinig bouwen. Er anders uitzien dan het script kost niets
  extra (DEC-45)
- **Grens:** minstens 90% van het script, 3 seeds, naast willekeurig
- **Echte proef of het recepten begrijpt:** daarna vragen we een product dat het nooit bouwde, bijvoorbeeld
  copper cable. Die assembler staat nergens in de oefenstof

## Wat we ervoor moeten maken

1. **Het spel:** assemblers, een actie "kies recept", labs, substations en twee ore soorten op één veld
2. **Groter veld en meer acties:** trede 4 vraagt naar schatting 40 tot 60 acties; nu mogen er 30
3. **Een script** dat twee lijnen samenbrengt. Dat is het grootste werk, want het huidige bouwt één lijn

## Zwakke plekken

- **Te lange reeks acties.** Eén fout vroeg in de bouw kan alles doen mislukken. Daarom de kleine treden 1 tot 3
- **Het netwerk ziet nu één gevraagd product.** Met tussenproducten als gears moet het meer zien. Dat vraagt
  een aanpassing, en misschien opnieuw trainen vanaf L1

## Vragen voor Koen

1. **Burner of electric drills?** *Advies: in trede 1 tot 5 burner drills, want die kent het netwerk al.
   Dan is de assembler het enige nieuwe. Electric drills daarna, als aparte stap*
2. **Mag het alle recepten al gebruiken?** In het echte spel vraagt een assembler eerst 10 red science met de
   hand. *Advies: ja, `automation` staat aan*
3. **Is 90% van wat het lab aankan goed als grens?** *Advies: ja*
4. **Volgorde:** eerst L2 trede 5 (aantal per minuut), of eerst trede 1 tot 4 hier? *Advies: eerst 1 tot 4 hier.
   Dat toont sneller of de aanpak werkt voor meerdere lijnen*
