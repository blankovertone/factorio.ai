# Voorstel — Ore-veld volzetten en belt balancers

**Status:** voorstel, 2026-12-31. **Nog niet goedgekeurd door Koen.** Er is niets
getraind en geen oefening gebouwd: enkel scripts en metingen (F74, F75).

**Plaats:** na stap 4A. Daar leert de AI één keten bouwen vanaf nul. Hier leert ze
veel ketens samen leggen, zodat ze elkaar niet in de weg zitten.

## A. Ore-veld volzetten

**Opdracht:** "breng zoveel mogelijk ore per minuut van dit veld in chests." Met
burner drills en zonder tweede ronde (Koen): ore onder de belts mag blijven liggen.

| | Voorstel |
|---|---|
| **Ziet** | het veld met ore, wat er staat, de snelheid en prijs van elk onderdeel |
| **Kan** | plaatsen, weghalen, vullen met coal, "klaar". Nieuw: een hele rij ineens |
| **Eindpunt** | ore per minuut in de chests, 2 minuten geteld na 3 minuten aanlopen |
| **Beloning** | ore per minuut tegenover het script op hetzelfde veld, min een deel van de bouwkost tegenover het script |

**Waarom die beloning:** elke drill die meetelt moet meer opbrengen dan hij kost, en
de 31e drill op een volle lane niet. De kost moet dus lichter wegen dan de ore.
Hoeveel precies stellen we in met het script. Volle belts belonen we niet apart.

**Beste opzet (script):** drills aan beide kanten van een belt, schouder aan
schouder. Een lane is vol na 30 drills, dus na 60 tegels. Kortere lijnen komen
samen op één belt met een splitter.

| Veld van 30×30 | Ore per minuut | Volle belts | Blijft liggen | Grondstof |
|---|---|---|---|---|
| Drills aan één kant | 2250 | 2,5 op 10 belts | 33% | 2610 |
| **Beide kanten, samengevoegd** | **2700** | **3 op 3 belts** | **20%** | 2910 |

**Opbouw:** (1) een veld van 5×5, één belt en één chest; (2) 10×10, twee lijnen;
(3) lijnen samenvoegen; (4) 30×30 met genoeg inserters; (5) een echt ore-veld met
een grillige rand.

**Vloer en plafond op 10×10:** 100 willekeurige onderdelen geven gemiddeld 4 ore per
minuut (150 van 200 keer niets), het script 300. Eerst nadoen is dus nodig.

**Zwakke plekken**
- **Veel acties.** Het script plaatst op 30×30 ruim 500 stuks; leertaak 1 laat er 30
  toe. Zonder een actie per rij wordt dit te lang. *Advies: een rij plaatsen als één
  actie, met dezelfde prijs per stuk*
- **De chests zijn de rem, niet het veld.** Een volle belt vraagt 26 burner
  inserters. Een houten chest is dan na 23 minuten vol
- **Coal gaat met de hand** en is na 22 minuten op. Eén coal geeft 6,7 ore
- Het script is niet bewezen het beste. De AI mag erboven scoren

**Electric drills later, bij stroom.** Ze nemen alle ore, ook onder de belts (F74).

## B. Belt balancers

**Opdracht:** "verdeel n belts over m belts." Gelijk (2-2, 4-4) en ongelijk (3-1, 1-4,
2-3 …). Enkel gele belts en hoogstens 4 breed (Koen).

| | Voorstel |
|---|---|
| **Ziet** | het bouwveld, waar belts binnenkomen en waar ze moeten vertrekken |
| **Kan** | belt, underground en splitter plaatsen (ook met voorrang), weghalen, "klaar" |
| **Eindpunt** | drie cijfers van 0 tot 1, zie hieronder |
| **Beloning** | het laagste van de drie, gemiddeld over de proeven, min een kleine bouwkost |

**De drie cijfers**, voor elke n naar m en los van hoe het gebouwd is:
1. **Ingangen gelijk:** wordt elke belt evenveel leeggemaakt?
2. **Uitgangen gelijk:** krijgt elke belt evenveel?
3. **Doorvoer:** hoeveel komt erdoor, tegenover het meeste dat kan? Dat is het
   kleinste van wat binnenkomt en wat weg kan. Bij 1 naar 4 zijn volle belts dus
   geen eis

**Test met meer dan alles open.** Een goedkope 2-3 haalde 1,00 met twee volle
ingangen. Met één ingang bleef een uitgang leeg, en soms viel alles stil.
*Advies: per poging alles open, elke ingang apart, en één uitgang dicht.*

**Wat het script haalt** ("altijd vol" = volle doorvoer bij elke keuze van open en
dichte belts):

| Balancer | Tegels | Grondstof | Alles open | Altijd vol |
|---|---|---|---|---|
| 2-2, 2-1, 1-2 | 2×1 | 24 | gelijk | ja |
| 4-4 klein / groot | 4×8 / 4×15 | 158 / 268 | gelijk | nee (tot 50%) / ja |
| 3-1 zonder / met lus | 3×2 / 5×4 | 48 / 87 | ongelijk (1:1:2) / gelijk | ja / ja |
| 1-3 | 5×4 | 87 | gelijk | ja |
| 1-4 | 4×2 | 70 | gelijk | ja |
| 2-3 en 3-2 | 5×10 | 183 | gelijk | ja |
| 4-2 en 2-4 klein / groot | 4×2 / 4×8 | 70 / 158 | gelijk | nee (tot 50%) / ja |
| Lanes van één belt | 3×3 | 32 | gelijk | ja |

- **Bij 3 belts is een lus nodig:** wat overblijft gaat terug naar het begin. Zonder
  voorrang op de splitter verliest de lus tot de helft. Met voorrang liep ze niet
  vast, ook niet na 10 minuten dicht en een uur draaien
- **Met een belt dicht of leeg** verdelen 4-4 en alles met een 3 of 4 niet altijd
  perfect: soms krijgt één belt het dubbele. Er staat er nooit een stil

**Opbouw:** 1-2 en 2-1, dan 2-2, 1-4, de lanes, 3-1, 4-4 en 2-3.
**Vloer:** 12 willekeurige onderdelen lieten in 400 pogingen 1 keer iets door.

**Zwakke plekken:** het script is een vaste tekening per soort, geen denkwerk; het
netwerk kan die vanbuiten leren. Toets daarom ook op een soort die het nooit zag.
Een lus is moeilijk te ontdekken.

**Rood en blauw:** een gele underground duikt onder 4 belts, een rode onder 6, een blauwe
onder 8 (F75). Onze 4-4 gebruikt de gele reikwijdte helemaal. Richtlijn: geel tot 4
breed, rood tot 6, blauw tot 8, dus 7-3 met blauw. Dit is afgeleid, niet getest.

## Grens om te slagen

Nog geen. Voorstel: eerst het netwerk het script laten nadoen en dan een grens kiezen
tegenover het script, met 3 seeds.

## Vragen aan Koen

1. Mag de AI een hele rij plaatsen als één actie? *Advies: ja*
2. Moet een balancer ook perfect gelijk blijven als er een belt dicht is? *Advies: nee,
   wel dat er geen belt stilstaat*
3. Wat eerst? *Advies: balancers tot 2-2, dan het ore-veld; dat gebruikt een splitter*
