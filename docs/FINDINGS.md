# Metingen

Elke meting heeft een datum en een commando of test. Tegenvallers horen er ook
bij. F1 t/m F58 (augustus): `archief/2026-08/docs/FINDINGS.md`.

## F59 — Snelheid van het echte spel met één kleine keten

**2026-12-31** · vaste pc, één server · `python -m game.benchmark`

| Wat | Tijd |
|---|---|
| Toestand lezen | 0,6 ms |
| Veld resetten | 2,0 ms |
| Reset + `drill → furnace → kist` bouwen | 6,1 ms |
| Hetzelfde + 1 minuut speltijd (3600 ticks) | 294 ms |
| 10 minuten speltijd (36 000 ticks) | 2857 ms |

Dat is ongeveer 12 600 ticks per seconde, of 210× realtime. Een eerdere losse
test gaf 395×; F63 verklaart het grootste deel van dat verschil. **Fout in deze
meting:** de coal was na 72 000 ticks op, dus latere herhalingen maten een
stilstaande keten. Opnieuw gemeten zonder die fout: 2883 ms, bijna gelijk.

## F60 — Dezelfde acties geven hetzelfde resultaat

**2026-12-31** · `tests/ingame/test_chains.py`

Twee ketens, elk 50 keer gereset, gebouwd en 900 ticks gedraaid: de toestand
was telkens exact gelijk.

## F61 — Naburige seeds geven dezelfde kaart

**2026-12-31** · seeds 1 t/m 12, terrein van 64×64 vergeleken

2 = 3, 4 = 5, 6 = 7, 8 = 9 en 10 = 11. Seeds 1000, 2000 … 10000 geven wel tien
verschillende kaarten. Belangrijk bij het trainen: "nieuwe kaarten" om op te
toetsen moeten echt nieuw zijn.

## F62 — Het script haalt de plaatketen op tien echte kaarten

**2026-12-31** · `tests/ingame/test_maps.py`

10 van 10 gelukt, telkens 12 tot 14 platen in één minuut. Gemeten met
de plek het dichtst bij het midden; op kaart 6 en 7 was de ore daar na 218 en
153 platen op (Koen). Sindsdien kiest het script de rijkste plek: 4329 tot 6561
ore per drill. **Beperking:** er is maar één drill nodig
en er was overal ruim plaats, dus dit zegt nog niets over krap terrein.

## F63 — Het echte spel is snel genoeg om kleine ketens op te trainen

**2026-12-31** · vaste pc · `python -m game.benchmark polling|size|observe|parallel`

Eén poging = reset, plaatketen bouwen en 1 minuut speltijd. Pogingen per
seconde, alle servers samen:

| Servers | Huidige code | Minder vaak vragen "klaar?" | Ook elke server op een eigen core |
|---|---|---|---|
| 1 | 3,5 | 5,7 | 21,8 |
| 4 | 13,4 | 19,8 | 85,4 |
| 12 | 26,3 | 46,9 | 207 |

- **`run()` vertraagde de server** (intussen opgelost) door voortdurend te vragen of hij klaar is:
  11 800 ticks per seconde, tegenover 19 700 zonder vragen
- **Een grotere fabriek kost weinig:** 200 ketens (800 machines) halen 12 500
  ticks per seconde, tegenover 19 200 met één keten
- **Vaak kijken naar een grote fabriek is wel duur.** `state()` duurt 0,6 ms bij
  één keten en 26 ms bij 200. Elke seconde speltijd kijken: 1569 ticks per
  seconde
- 12 servers gebruiken 4 tot 7 GB geheugen

**Voorbehoud:** er draaiden andere programma's mee, dus de cijfers zijn een
richting. Na het herstel van `run()` haalden 12 servers 172 pogingen per seconde in de
snelste stand, en slaagden alle speltests daarin. Zonder eigen
core liep het soms onverklaard dubbel zo snel. **Niet gemeten:** de rekentijd van
het netwerk, grote fabrieken op meerdere servers, meer dan 12 servers.

## F64 — Een gebruikte kaart gaf een ander resultaat dan een verse

**2026-12-31** · onafhankelijke controle · `tests/ingame/test_clean_episodes.py`

`clear()` liet items op de grond, ontgonnen erts en vervuiling staan. Dezelfde
acties gaven 3 ore op een schone kaart en 4 na een eerdere poging. Hersteld: het
erts wordt teruggezet uit een kopie, in ongeveer 4 ms.

## F65 — Alle ketens lukken op tien kaarten, voor vier soorten ore

**2026-12-31** · `tests/ingame/test_maps.py`

Zes producten (ore van vier soorten, twee soorten platen), telkens zonder belt,
met belt en met een bocht: 180 van 180 leveren in één minuut 13 of 14 stuks.
De andere ore ligt vaak buiten het gebied van 64×64 rond het ijzer, daarom kan
een kaart ook rond een andere soort gekozen worden.

## F66 — Veel open kaarten vertragen de server

**2026-12-31** · losse meting, server op een eigen core

| Open kaarten | 1 | 5 | 10 | 20 | 40 |
|---|---|---|---|---|---|
| ticks per seconde | 93 900 | 66 100 | 51 000 | 37 000 | 22 000 |

Een nieuwe kaart openen kost ongeveer 1,3 s. Verdeel kaarten dus over servers.

## F67 — Hetzelfde kaartnummer gaf niet altijd dezelfde bomen

**2026-12-31** · 16 kopieën van elke kaart · `tests/ingame/test_maps.py`

Factorio haalt een boom onder nieuwe ore weg met 70 tot 80% kans, en dat toeval
hangt af van wat de server eerder deed. Zes van de tien kaarten verschilden, met
hoogstens 25 bomen. We halen nu alle bomen op ore weg; daarna waren alle kaarten
gelijk op vier servers. Ore, rotsen en kliffen verschilden nooit.

## F68 — Burner drills op coal kunnen elkaar blijven voeden (tip van Koen)

**2026-12-31** · losse proef op een eigen server, 30 minuten speltijd

Twee burner drills met de pijl naar elkaar, of vier in een vierkant dat rondgaat:
2 coal in één drill volstaat om alles te starten. Binnen 5 minuten zit elke drill
vol met 50 coal en wacht dan. Eén drill alleen legt één coal op de grond en valt
stil. **Niet getest:** 6 of 8 drills, en of ze vanzelf hervatten als je coal wegneemt.

## F69 — Leertaak 1: het script lost alles op, willekeurig bijna niets

**2026-12-31** · 300 seeds per fout ·
`python -m tasks.repair measure --first 10000 --seeds 300`

| Speler | 13 fouten (3900 pogingen) | Geen fout (300) |
|---|---|---|
| Script | 3900 | 300 |
| Willekeurig | 2 | 168 |
| Willekeurig, enkel dicht bij de fabriek | 16 | 141 |
| Niets doen | 0 | 300 |

- **Eerst nadoen, dan RL:** met willekeurig spelen komt er bijna nooit een beloning
- Het script gebruikt enkel wat een speler ziet, en doet gemiddeld 1 tot 4 acties
- Na 5 willekeurige acties loste het script nog 240 van 240 situaties op. Het kan
  een netwerk dus ook halverwege verbeteren
- Een keten die werkt levert 15 stuks per minuut; 13 is genoeg om te slagen

**Niet gemeten:** echte kaarten en twee fouten tegelijk.

## F70 — Leertaak 1 met verspilling en brede hindernissen

**2026-12-31** · 300 nieuwe seeds per fout, 6 servers · vervangt F69 voor de
huidige regels ·
`python -m tasks.repair measure --first 20000 --seeds 300`

| Speler | 15 fouten (4500 pogingen) | Geen fout (300) |
|---|---|---|
| Script | 4500 | 300 |
| Willekeurig | 0 | 165 |
| Willekeurig, enkel dicht bij de fabriek | 19 | 143 |

- Het script laat nooit iets nutteloos staan. Brede hindernissen vragen gemiddeld
  7 tot 8 acties, hoogstens 13 van de 20
- **Wat nutteloos is, klopt in het spel:** in 359 herstelde fabrieken kostte het
  weghalen van alles wat nutteloos heet (663 gebouwen) hoogstens één item. Eén
  nuttig gebouw weghalen deed de levering 1077 van 1077 keer mislukken
- Na 5 willekeurige acties loste het script nog 600 van 600 situaties op

**Beperkingen:** enkel het grasveld, één fout tegelijk. Een inserter die alleen
coal naar een machine brengt, telt nu als nutteloos. Dat moet anders zodra de AI
zelf coal aanvoert (stap 5.2).

## F71 — Proef: het netwerk doet het script bijna perfect na

**2026-12-31** · één seed, oude regels (vóór F70), grasveld zonder hindernissen en
zonder volle chest · 200 nieuwe situaties per fout · branch `task1-network`

| Speler | Geslaagd (van 2000) | Na 5 willekeurige acties (van 900) |
|---|---|---|
| Willekeurig | 102, allemaal "geen fout" | niet gemeten |
| Script | 2000 | 898 |
| Netwerk | 1991 | 868 |
| Netwerk na één ronde verbeteren door het script | 1996 | 871 |

- **Zwakste punt:** een nieuwe plaats kiezen voor een drill als de ore op is: 192
  van 200, en 90 van 100 na willekeurige acties
- Het herhaalde soms een geweigerde actie. Daarom ziet de AI voortaan ook waar
  een actie mislukte
- De winst van de verbeterronde kan toeval zijn

**Beperkingen:** een tussenstand, geen 3 seeds. Ongeveer 2,4% van de
validatie-opstellingen kwam ook in de training voor; voor de testseeds is dat niet
gemeten.

## F72 — Gewone belts rond een hindernis, en 30 acties

**2026-12-31** · 300 nieuwe seeds per fout (50000 en verder), daarna 100 per fout
met 30 acties (70000 en verder) · vervangt de getallen van F70 ·
`python -m tasks.repair measure --first 50000 --seeds 300`

| Speler | 15 fouten (4500 pogingen) | Geen fout (300) |
|---|---|---|
| Script | 4500 | 300 |
| Willekeurig | 1 | 159 |
| Willekeurig, enkel dicht bij de fabriek | 14 | 134 |

- **Undergrounds op open grond:** 0 keer. Onder smal water door in 27% van de
  gevallen, onder een smalle klif in 36%; anders is eromheen goedkoper
- **Een omweg vraagt meer acties:** gemiddeld 13 bij breed water, hoogstens 19.
  Daarom mag een poging nu 30 acties hebben. De oefeningen bleven gelijk (36 000
  vergeleken)
- **Ook met 30 acties** lukte alles: 1600 van 1600. Na 5 willekeurige acties
  loste het script 300 van 300 brede hindernissen op, telkens opgeruimd
- **Afbreken loonde even:** met goedkope acties en volledige teruggave wilde het
  script een goede fabriek herbouwen. Wat er al stond, brengt daarom niets op

**Beperkingen:** enkel het grasveld, één fout tegelijk.

## F73 — Staal: ijzer twee keer door een furnace

**2026-12-31** · één burner drill, grasveld en tien kaarten ·
`tests/ingame/test_chains.py`, `test_maps.py`; tijden met losse scripts

| Wat | Gemeten |
|---|---|
| Staal per minuut | 3, bij elke vorm (0 tot 14 belts) |
| Eerste staal | na 41 seconden zonder belt, 49 met 14 belts |
| Wat de rem is | de drill; de tweede furnace kan 3,75 per minuut aan |
| Coal na 20 minuten | overal nog genoeg |

- **Staal moet onderzocht zijn**, anders weigert de tweede furnace zelfs de iron
  plates. Onze werelden zetten dat nu aan. Aan leertaak 1 verandert dat niets (384
  pogingen met en zonder vergeleken)
- **Een toets voor staal moet langer duren:** 1 minuut aanlopen en 2 minuten tellen.
  Dan geeft een herstelde keten 6 tot 8 staal
- **Een voorraad misleidt:** 100 platen in de eerste furnace houden een dode keten
  8 minuten aan de gang. De controle op nieuw gedolven ore vangt dat op

**Niet getest:** een belt tussen de twee furnaces, en staal in de leertaak zelf.

## F74 — Ore-veld: 80% raakt weg met burner drills, 3 volle belts uit 30×30

**2026-12-31** · grasveld, 1000 ore per tegel, belts leeggemaakt door gratis machines ·
`python -m game.ore_field` · `tests/ingame/test_ore_field.py`

| Veld 30×30 | Drills | Ore/min | Belts (volle) | Lanes gevuld | Blijft liggen | Grondstof | Leeg na* |
|---|---|---|---|---|---|---|---|
| Eén kant | 150 | 2250 | 10 (2,5) | 0 en 50% | 33% | 2610 | 27 min |
| Beide kanten | 180 | 2700 | 6 (3,0) | 50 en 50% | 20% | 2826 | 27 min |
| Beide kanten, samengevoegd | 180 | 2700 | 3 (3,0) | 100 en 100% | 20% | 2910 | 27 min |
| Electric, dicht | 76 | 2280 | 4 (2,5) | 60 en 67% | 0% | 2320 | 60 min |
| Electric, wijd | 48 | 1440 | 4 (1,6) | 40 en 40% | 0% | 1549 | 76 min |

\* met 100 ore per tegel en coal bijgevuld. Tien keer zoveel ore duurt naar
berekening tien keer zo lang.

- **Lange lijnen zijn goedkoper, tot 60 tegels.** 30×60 geeft 5400 per minuut op 6
  belts, 60×60 geeft 10 800 op 12. Op 30×80 halen 480 drills ook maar 5400: een kwart
  graaft voor niets
- **Een volle belt vraagt 26 burner inserters** (900 per minuut), of 18 gewone. Met
  8 per belt komt van 2700 ore maar 944 in de chests; met 28 alles
- **50 coal** houdt een drill 22 minuten draaiend, goed voor 333 ore
- **Vals getal onderweg:** een kleiner veld na een groter gaf tot 3× te veel ore, omdat
  oude drills buiten het nieuwe gebied doorwerkten. Opgelost en opnieuw gemeten

**Beperkingen:** electric met gratis stroom; de palen tellen mee, de stroombron niet.
Geen echte kaart, geen grillige rand. Op velden met een onhandige maat blijven belts half
leeg: 33×31 geeft 3,5 volle belts op 7.

## F75 — Balancers tot 4 breed werken, ook met een belt dicht of leeg

**2026-12-31** · elke keuze van volle en lege ingangen en open en dichte uitgangen ·
`python -m game.balancers every`, `uneven`, `jams` · `tests/ingame/test_balancers.py`

**De gewone ontwerpen**

- **Met alles open en vol verdeelt elk ontwerp gelijk**, behalve 3-1 zonder lus (1:1:2)
- **Volle doorvoer in elk geval:** 2-2, 2-1, 1-2, 1-3, 3-1, 1-4, 2-3, 3-2, en de grote
  4-4, 4-2 en 2-4. De kleine 4-4 verliest in 20 van 225 gevallen tot de helft
- **Een lus zonder voorrang op de splitter** verliest 25 tot 50% als er belts dicht of
  leeg zijn. Met voorrang niets
- **Niet vastgelopen** na 10 minuten dicht en een uur draaien, ook met één lane
- **Niet perfect gelijk als er een belt dicht of leeg is:** 4-4 en alles met een 3 of 4,
  hoogstens dubbel zoveel op één belt. Geen belt staat stil. Daarvoor dient de tweede reeks
- **Alles open testen volstaat niet:** een 2-3 met een splitter minder haalt dan 1,00,
  maar laat met één ingang een uitgang leeg of valt stil
- **Een balancer verplaatst niets tussen de lanes**, behalve de lane balancer

**Altijd gelijk** (namen op `even`; Koen, DEC-36). Alle drie de cijfers minstens 0,98 in
elk geval:

| Soort | Gevallen | Tegels | Splitters | Grondstof |
|---|---|---|---|---|
| 1-3 | 7 | 5×10 | 7 | 234 |
| 3-1 | 7 | 5×10 | 7 | 236 |
| 2-3 | 21 | 6×12 | 8 | 272 |
| 3-2 | 21 | 6×12 | 8 | 280 |
| 1-4 | 15 | 7×12 | 10 | 331 |
| 2-4 | 45 | 8×14 | 11 | 382 |
| 4-2 | 45 | 8×14 | 11 | 374 |
| 4-4 | 225 | 13×20 | 16 | 788 |

- **Eerst gezocht in een rekenmodel**, dan in het spel gemeten. Een 4-4 met 14 splitters
  was in het model niet altijd gelijk; met 16 hangt het af van hoe de lus gekruist is
- **Ook met ongelijke, niet volle aanvoer gelijk** (20, 12, 6 en 0 burner inserters,
  elke ingang krijgt elk aantal een keer, alles open en telkens één uitgang dicht;
  `uneven`). De gewone ontwerpen dan niet: met een uitgang dicht geeft de 4-4 684, 342 en
  342, en de kleine 4-2 haalt met alles open 82%. Bij vier volle belts lijkt die in orde
- **Niet vastgelopen** na 10 minuten dicht en een uur draaien, ook met één lane
- **Een burner inserter brengt 36 items per minuut**: 24 geven 864, 28 een volle belt
- **Een grote lus heeft tijd nodig:** de ingangen van de 4-4 waren na 5 minuten in 29
  gevallen nog tot 22% ongelijk, na 15 minuten niet meer. De uitgangen waren meteen gelijk
- **Het idee is bekend** als "universal balancer": de overloop van dichte belts gaat terug
  naar het begin ([wiki](https://wiki.factorio.com/Balancers)). Er is geen ontwerp
  overgenomen; een eigen programma plaatste de splitters en legde de belts

**De drie kleuren, uit het spel gelezen** (`colours`; enkel geel is nagemeten):

| Belt | Per minuut | Duikt onder | Grondstof belt / underground / splitter |
|---|---|---|---|
| Geel | 900 | 4 belts | 1,5 / 8,75 / 23,5 |
| Rood | 1800 | 6 belts | 11,5 / 48,75 / 68,5 |
| Blauw | 2700 | 8 belts | 51,5 / 148,75 / 448,5 |

De ontwerpen zijn zelf getekend, niet opgezocht. **Niet getest:** rode en blauwe belts,
7-3, 3-4, 4-3 en 3-3, halfvolle belts bij de tweede reeks, en of er kleinere ontwerpen
bestaan.

## F76 — Staal en stone bricks als examen: het script haalt alles

**2026-12-31** · leertaak 1 met een gekozen product, grasveld, 100 seeds per fout vanaf
70000 · `python -m tasks.repair measure --product steel-plate` (of `stone-brick`) ·
`tests/tasks/test_exam_products.py`

| Geslaagd op 1600 | Staal | Bricks |
|---|---|---|
| Script | 1600, geen verspilling | 1600, geen verspilling |
| Willekeurig | 55 | 57 |
| Niets doen | 100 | 100 |

- **Niets doen slaagt enkel bij "geen fout"**, en willekeurig bijna alleen daar
- **30 acties volstaan:** gemiddeld 4,1, hoogstens 19 (breed water)
- **De gewone oefening is niet veranderd:** 116.000 situaties en 960 gespeelde
  pogingen zijn byte voor byte gelijk aan vroeger
- **Bricks lijken op platen, staal niet** (twee furnaces). Twee aparte scores dus
- **Verborgen fout bij staal:** zonder coal in de laatste inserter toont het spel "wacht
  op items" in plaats van "geen brandstof". Apart rapporteren in het examen

**Niet getest:** een netwerk op deze producten, en deze producten op echte kaarten.

## F77 — Twee volle belts door een splitter mengen niet, ook zonder filter

**2026-12-31** · gezien door Koen op de kijkserver (4 naar 4, small) · 1.1.110, enkel
`base` · losse splitter zonder filter of voorrang, losse scripts

| Aanvoer | Uitgang 1 (iron + copper) | Uitgang 2 |
|---|---|---|
| twee volle belts, 0 tot 8 ticks na elkaar gestart | 900 + 0 | 0 + 900 |
| twee volle belts, 9 tot 16 ticks na elkaar | 0 + 900 | 900 + 0 |
| 62 en 62 burner drills (beide vol) | 900 + 0 | 0 + 900 |
| 40 en 40 burner drills | 299 + 300 | 301 + 300 |
| 64 en 40 burner drills | 538 + 210 | 362 + 390 |

- **Verklaring** (past bij de metingen, niet in de spelcode nagekeken): de splitter
  legt items om de beurt links en rechts. Komen ze exact om en om binnen, dan gaat
  alles van één belt telkens naar dezelfde kant. Welke kant hangt af van het moment
- **Niet door ons plaatsen:** gebouwd door construction robots geeft hetzelfde, 52 van
  54 keer exact gelijk aan het script. De andere 2 keer was de verdeling 50/50; bij
  een herhaling was dat links omgekeerd aan rechts: elke lane blijft één soort
- **Een volle belt mengt nooit** (Koens idee), waar de items ook vandaan komen. Burner
  inserters: 16 en 16 (5,1 items per tegel) mengt gelijk, 24 en 24 (7,7) en meer niet.
  Vol is 8 per tegel, bij loaders en inserters evenveel
- **Minder vol mengt enkel als de aanvoer niet in de maat loopt.** Evenveel drills die
  tegelijk starten mengen ook bij 16 en 16 niet. Een voor een gestart of ongelijk in
  aantal wel, maar zelden 50/50 (32 en 32: 224 + 282 en 269 + 212)
- **De hoeveelheid per uitgang is in al die gevallen gelijk**, op enkele procenten na
- **Gegarandeerd half om half:** twee volle belts samen op één, en dan weer splitsen.
  Ook dan is elke lane één soort
- **Ook met de hand:** Koen zette zelf splitters tussen volle belts: elke lane blijft
  één soort, soms links gekruist en rechts rechtdoor
- **De research `logistics` maakt niets uit:** 72 proeven zonder en 72 met geven exact
  hetzelfde. Hij stond wel uit op onze servers, wat in een echt spel niet kan
- **Niet verklaard:** een handgebouwde opstelling van Koen mengde eerst half om half en
  daarna niet meer; nabouwen met één lane gaf dat mengen niet
- **Bekend, en volgens de makers geen bug:** al gemeld in 0.12, 0.18 en 1.1.80, telkens
  afgesloten als "not a bug" (https://forums.factorio.com/viewtopic.php?p=585390)
- **Een balancer verdeelt hoeveelheid, geen soorten**
- **Vier volle belts bewijzen niets** over een 4 naar 4: er valt niets te verdelen.
  Toon en beoordeel balancers met ongelijke aanvoer

## F78 — Leertaak 1 op echte kaarten: het script haalt alles

**2026-12-31** · 14 soorten fouten, kaarten 1 tot 60 ·
`python -m tasks.repair measure --step 3` · `tests/tasks/test_real.py`

| | Geslaagd |
|---|---|
| Script | 2800 van 2800, geen verspilling |
| Willekeurig | 52 van 1400 |
| Niets doen | 100 van 1400 |

- **Willekeurig en niets doen slagen (bijna) enkel bij "geen fout"**
- **Water valt weg:** smal water naast erts vonden we in 6 van 240 gevallen, breed water
  met een korte omweg nooit. Op het grasveld blijven die fouten wel
- **Even snel als het grasveld:** resetten 124 ms tegenover 119
- De gewone oefening is byte voor byte gelijk gebleven

**Niet getest:** een netwerk op echte kaarten, en staal of bricks daar.

## F79 — Twee fouten tegelijk: het script lost alles op, willekeurig niets

**2027-01-01** · echte kaarten, 74 combinaties, 20 seeds per combinatie ·
`python -m tasks.repair measure --step 4` · `tests/tasks/test_pairs.py`

| | Geslaagd | Acties |
|---|---|---|
| Script | 1480 van 1480, geen verspilling | gemiddeld 6,0, hoogstens 17 |
| Willekeurig | 0 van 1480 | |

- **Elke fout zit in een ander onderdeel**, zodat één herstelling nooit beide oplost
- **30 acties volstaan**, grenzen en beloning zijn niet aangepast
- **Het netwerk zakt op echte kaarten zonder extra training:** seed 0 haalt 387 van 420,
  op het grasveld 419 van 420 met dezelfde seednummers. Zwak: brede klif 8 van 30, smalle klif
  24 van 30, erts op 26 van 30. Eén netwerk, 30 seeds per fout: een eerste blik

**Niet getest:** een netwerk op twee fouten tegelijk.

## F80 — Leertaak 1 op het grasveld gehaald: het netwerk doet het script na

**2027-01-01** · 3 seeds, 200 nieuwe situaties per fout, één keer gespeeld · het script
nagedaan op 196.538 situaties, dan tot twee rondes DAgger ·
`python -m learn.evaluate --on test --first 2000 --seeds 200`

| Geslaagd | Willekeurig | Script | Seed 0 | Seed 1 | Seed 2 |
|---|---|---|---|---|---|
| Alle fouten (3200) | 115 | 3200 | 3195 | 3195 | 3196 |
| Zwakste fout | 0% | 100% | 97,5% | 98,5% | 98,5% |
| "Geen fout" met rust gelaten | 57,5% | 100% | 100% | 100% | 100% |
| Na 5 storende acties (1600) | niet gemeten | 1600 | 1589 | 1586 | 1590 |

- **Alle grenzen van L1 gehaald** (95%, 90% per fout, 95% bij "geen fout"), met elke seed
- **Weinig variatie op gras:** 76% van de opstellingen kwam ergens anders op het veld ook
  in de training voor. Op de 778 volledig nieuwe: 99,4 tot 99,5%
- **Zwakst** bij erts dat op is en smal water. Na storende acties gaat het meestal mis waar
  het script eerst iets zou weghalen
- **GPU-rem** (`--gpu-share 0.6`): gemiddeld 55% in plaats van 97%, 174 W in plaats van 252 W,
  en exact dezelfde gewichten. Trainen duurt 1,7 keer zo lang

**Niet getest:** dit zegt nog niets over echte kaarten of andere producten.

## F81 — Examen: het netwerk herstelt ook staal en bricks, zonder erop te trainen

**2027-01-01** · 3200 situaties per product, één keer gespeeld, 3 seeds uit F80 ·
`python -m learn.evaluate --product steel-plate|stone-brick`, `python -m learn.exam`

| | Willekeurig | Script | Seed 0 | Seed 1 | Seed 2 |
|---|---|---|---|---|---|
| Staal: ver van furnaces (2235) | 0 | 2235 | 2228 | 2225 | 2228 |
| Staal: aan de furnaces (765) | 0 | 765 | 746 | 727 | 729 |
| Staal: geen fout (200) | 112 | 200 | 200 | 200 | 200 |
| Bricks: ver van furnaces (2262) | 0 | 2262 | 2253 | 2253 | 2256 |
| Bricks: aan de furnaces (738) | 0 | 738 | 738 | 738 | 738 |
| Bricks: geen fout (200) | 111 | 200 | 200 | 200 | 200 |

- **Zwakte bij staal:** de inserter tussen twee furnaces, die in de training nooit voorkwam.
  Staat die verkeerd om, dan herstelt het netwerk 64, 44 en 45 van 81. Anders zegt het
  meteen "klaar". Dat zijn 90 van de 117 mislukkingen
- **De verborgen kolenfout** (de laatste inserter toont geen `no_fuel`): 36 van 36, elke seed
- **Bricks zeggen weinig:** voor het netwerk ziet een brick eruit als een plate

## F82 — Zonder extra training zakt het netwerk op echte kaarten vooral op kliffen

**2027-01-01** · testkaarten 4001-4060, 3 seeds uit F80 (alleen op gras getraind) ·
`python -m learn.evaluate --step 3 --on test --seeds 100`, en `--step 4 --on test --seeds 5`

| Geslaagd | Willekeurig | Script | Seed 0 | Seed 1 | Seed 2 |
|---|---|---|---|---|---|
| Eén fout (1400) | 52 | 1400 | 1304 | 1295 | 1284 |
| - smalle klif (100) | 0 | 100 | 77 | 69 | 69 |
| - brede klif (100) | 0 | 100 | 43 | 44 | 38 |
| - erts op (100) | 0 | 100 | 95 | 92 | 83 |
| - geen fout (100) | 52 | 100 | 91 | 93 | 98 |
| Twee fouten tegelijk (370) | 0 | 370 | 314 | 315 | 300 |

- **De grenzen van L1 zijn hier niet gehaald** (95% van het script, 90% per fout)
- **Twee fouten tegelijk lukt al voor 81 tot 85%**, terwijl het maar op één fout getraind is
- De andere tien fouten: 98 tot 100 van 100
- Testseeds 4.050.000-4.051.399 en 4.060.000-4.060.369 zijn nu gebruikt; een volgend
  eindresultaat begint erachter (`--first 1400` en `--first 370`)

## F83 — Bijtrainen op echte kaarten: kleine winst, brede kliffen slechter

**2027-01-01** · alleen seed 0, dus een tussenstand · 3 rondes, 2,5 uur ·
`python -m learn.maps --seeds 0`; daarna 60 andere validatieseeds per fout
(`learn.evaluate --step 3 --on validation --first 5000 --seeds 60`)

| Geslaagd van 60 | Script | Vóór | Na |
|---|---|---|---|
| Erts op | 60 | 55 | 58 |
| Smalle klif | 60 | 46 | 50 |
| Brede klif | 60 | 39 | **23** |
| Geen fout | 60 | 54 | 60 |

- **Bij het kiezen van het model:** echte kaarten van 91,1 naar 93,6%, gras van 99,7 naar 100%.
  Rondes 2 en 3 gaven niets extra
- **Waar het misgaat bij brede kliffen:** vaak legt het netwerk de ingang van de underground
  goed, maar haalt dan iets weg in plaats van de uitgang te leggen
- **Weinig voorbeelden:** 134 tot 170 brede kliffen per ronde van 4000 potjes. Het leert de
  training bijna foutloos (loss 0,0005), maar op nieuwe kaarten wordt het niet beter. Dat
  wijst op te weinig verschillende kliffen; dat is een vermoeden, niet getest
- **20 validatieseeds per fout is te weinig** om een model te kiezen: de achteruitgang bij
  brede kliffen viel daarin niet op

De testseeds zijn hiervoor niet gebruikt.

## F84 — Kliffen gaan mis door hun vorm, niet omdat het kliffen zijn

**2027-01-01** · vraag van Koen: maken assemblers in de weg een verschil? · losse metingen,
geen vaste test

- **In het spel geen verschil:** een underground gaat met 3 en 4 tegels ertussen onder een
  assembler door, met 5 niet. Zonder iets ertussen is dat precies hetzelfde
- **Vorm:** op het grasveld zijn alle kliffen zuivere rechthoeken, op echte kaarten 6% (smal)
  en 2% (breed). 300 situaties per soort
- **Uiterlijk telt nauwelijks bij brede kliffen:** dezelfde situatie met water of iets onbekends in plaats
  van klif geeft hetzelfde resultaat. Zelfde antwoord als het script bij brede kliffen op
  echte kaarten: klif 52%, water 51%, onbekend 49% (433 beslissingen, seed 0); op gras 99,6 tot 99,8%
- **Een gebouw van iemand anders ziet het netwerk nu niet als hindernis** (12 tot 40% juist,
  nagebootst met losse tegels). Het kan ook echt afgebroken worden: `remove` lukt op een assembler

## F85 — Kaarten zonder kliffen: netwerken halen 98 tot 99% zonder extra training

**2027-01-01** · DEC-38 · 60 validatieseeds per fout, 12 fouten, maps die niet voor het
trainen dienen · `learn.evaluate --step 3 --on validation --first 1000 --seeds 60`

- **De kaarten:** erts en water zijn op alle 310 kaarten gelijk aan die met kliffen; bomen en
  rotsen 1.386.920 → 1.422.101
- **Verzamelen** met 8 servers tegelijk: 73 seconden voor 310 kaarten

| Geslaagd | Willekeurig | Script | Seed 0 | Seed 1 | Seed 2 |
|---|---|---|---|---|---|
| Alles, van 720 | 40 | 720 | 706 | 712 | 709 |
| Erts op, van 60 | 0 | 60 | 55 | 57 | **52** |
| Volle chest, van 60 | 0 | 60 | 58 | 58 | 58 |
| Geen fout, van 60 | 40 | 60 | **53** | 58 | 60 |

- **Vet haalt de grens van L1 niet** (90% per fout, 95% bij geen fout). Alleen seed 1 haalt ze
  allemaal; L1 vraagt dat elke seed slaagt
- De andere negen fouten: 59 of 60 van 60
- Dit zijn validatieseeds, geen eindresultaat. De testseeds zijn niet gebruikt

## F86 — Assemblers in de weg: recht lukt, verspringend niet

**2027-01-01** · L1 trede 5 (DEC-37), grasveld, zonder extra training · 60 validatieseeds per
fout · `learn.evaluate --step 5 --on validation --seeds 60`

| Geslaagd van 60 | Willekeurig | Script | Seed 0 | Seed 1 | Seed 2 |
|---|---|---|---|---|---|
| Eén assembler | 0 | 60 | 55 | 53 | 55 |
| Twee naast elkaar | 0 | 60 | 60 | 59 | 54 |
| Twee tot vier verspringend | 0 | 60 | **30** | **29** | **35** |
| Niets kapot, assemblers ernaast | 34 | 60 | 60 | 60 | 60 |

- **De vorm lijkt de oorzaak**, zoals bij kliffen (F84): een rechte rij van 6 tegels lukt, een even
  brede of bredere verspringende groep maar 10 tot 15 van 32. Het blijft een samenhang: zo'n
  groep verschilt ook in aantal en in lengte van de omweg
- **Hoe het misgaat:** het netwerk probeert vaak op de assembler te bouwen. Afbreken probeert het nooit
- **Script op alle 6 producten:** 480 van 480, hoogstens 14 van de 30 acties

## F87 — Bijtrainen met assemblers helpt, één soort omweg lukt nog niet

**2027-01-01** · alleen seed 0 · 2 rondes, `python -m learn.maps --seeds 0` · gemeten op 60
andere validatieseeds per fout (`learn.evaluate --step 2, 3 en 5 --on validation --first 2000 --seeds 60`)

| Geslaagd | Willekeurig | Script | Vóór | Na |
|---|---|---|---|---|
| Gras, van 960 | 34 | 960 | 960 | 958 |
| Echte kaarten, van 720 | 34 | 720 | 709 | **720** |
| Eén assembler of twee naast elkaar, van 120 | 0 | 120 | 117 | 120 |
| Verspringende groep, van 60 | 0 | 60 | 26 | **41** |
| Assemblers, niets kapot, van 60 | 36 | 60 | 60 | 60 |

- **Grenzen van L1 voor seed 0:** gehaald op gras en echte kaarten, niet bij assemblers
  (92% in plaats van 95%, verspringend 68% in plaats van 90%)
- **Wat overblijft is één route:** eerst opzij en dan met een underground eronder. Daarvan lukken er
  3 van 21; recht eronder 17 van 18, helemaal eromheen 21 van 21 (naar de route van het script)
- **Hoe het misgaat:** in 18 van de 19 verloren potjes haalt het een goed stuk weg, legt het terug
  en herhaalt dat tot de acties bijna op zijn
- **Weinig voorbeelden:** ongeveer 410 van de 12.000 potjes hadden zo'n route. Ronde 2 gaf bij
  het kiezen maar 34 → 36 van 60. Of meer voorbeelden helpt, is niet getest
- **Servers:** het geheugen is de grens. Met 12 werd de training gestopt, 8 gaat (11 tot 16 potjes per seconde)
- Niet getest: seed 1 en 2, twee fouten tegelijk. De testseeds zijn niet gebruikt. De 30
  validatiekaarten dienden ook om het model te kiezen, met andere seeds

## F88 — Koen speelt 10 oefeningen: de route klopt, de manier van bouwen niet altijd

**2027-01-01** · L1 trede 2 en 5, seeds 2.900.000-2.900.009, tien verschillende situaties · opnames in
`runs/koen-plays/` (niet in git), met nummer 11 als tweede oplossing van 10 · script en netwerk speelden
dezelfde seeds

Koen, script en netwerk losten alles op, zonder overbodige gebouwen. Het netwerk deed in
alle tien exact hetzelfde als het script. De verschillen:

| Wat Koen doet | Script | In oefening |
|---|---|---|
| Draait of vervangt in één actie | haalt weg en legt opnieuw | 2, 3, 6-10 |
| Belt naar belt met een belt | soms een inserter ertussen (DEC-39) | 6, 10 |
| Onder de assembler als het in één keer kan | eromheen (DEC-41) | 9, 10 |
| Drill volledig op vers erts, oude lijn opgeruimd | halve drill op vers erts | 5 |
| Coal met de hand uit de volle chest; een volle chest is normaal (DEC-40) | tweede chest erachter | 4 |

- **Gelijk:** de omweg rond water, klif en een rij van twee assemblers (6, 7, 8)
- **Oefening 10 op twee manieren:** de underground recht aansluiten met een kleine omweg vooraf,
  of hem opzij laten laden op de plaats van de bocht. Beide werkten met één drill
- Tien situaties tonen verschillen, geen gemiddelde. Het netwerk leerde hier nog niets van

## F89 — Het script draait en vervangt een belt in één actie

**2027-01-01** · script voor en na, dezelfde seeds, 1326 tests geslaagd · branch `belt-replace`

| | n | Opgelost voor → na | Acties | Inserter tussen belts |
|---|---|---|---|---|
| 40 brede hindernissen | 40 | 40 → 40 | 12,10 → 11,57 | 14 → 0 |
| L1 trede 2 | 640 | 640 → 640 | 4,02 → 3,33 | 62 → 0 |
| L1 trede 5 | 320 | 320 → 320 | 5,64 → 4,95 | 53 → 0 |

- Een inserter tussen twee belts komt er alleen nog als niets anders past in de resterende acties
- Het netwerk speelt nog exact zoals voordien en moet opnieuw trainen. Schatting: 1¼ uur per seed,
  door de oude voorbeelden opnieuw te laten beantwoorden en één ronde zelf spelen toe te voegen
- Eén mislukking, voor en na gelijk: trede 4, seed 90000. Niet opgelost

## F90 — Koen lost op waar het netwerk vastloopt

**2027-01-01** · seed 0 na extra training, seeds 2.900.100-159 en 2.900.200-204, één seed van het netwerk

| Situatie | Netwerk |
|---|---|
| Assemblers, 3 tegels van de lijn weg | 26 van 27 |
| Assemblers, 6 tegels weg | 9 van 32 |
| Assemblers, 9 tegels weg | 0 van 1 |
| Breed water, brede klif, erts op, belt te kort | 20 van 20 |

Koen loste zes mislukte op (12-17), het script ook. In de zes haalde het netwerk telkens hetzelfde
stuk weg en legde het terug. In 12 en 14 stond de oplossing er na 6 acties bijna.

- **Zelfde route als het script:** 12, 13, 14 en 17, met een kortere underground (DEC-43)
- **Andere route:** 15 onderlangs, tweede keer met verplaatste inserter en minder bochten; 16 met
  een gedraaide drill en een nieuwe lijn met één bocht
- **16, tweede keer:** eerst herstellen, dan de drill draaien zodat de oude lijn leegloopt, dan de
  nieuwe lijn, en de oude inserter als laatste weg (DEC-42)

## F91 — Vanaf nul bouwen: erts naar chest lukt al zonder oefening, platen niet

**2027-01-01** · grasveld, alleen de ore en de chest staan er, seeds 2.900.300-339, één netwerk (seed 0 na
extra training, F87) · proef en resultaten in `runs/from-zero/` (niet in git) · willekeurig niet gemeten

| | Ore, coal of stone naar de chest | Platen naar de chest |
|---|---|---|
| Script | 20 van 20 | 20 van 20 |
| Netwerk, hierop nooit getraind | 19 van 20 | 0 van 20 |

Bij platen legt het netwerk in de zes bekeken mislukkingen vijf keer een lijn zonder furnace, en
doet het één keer niets. Dit is een verkenning voor stap 4A, geen examen.

## F92 — Koen bouwt vanaf nul: één lijn, en zoveel mogelijk platen

**2027-01-01** · oefeningen 21-27, alleen ore en chest, grasveld · opnames in `runs/koen-plays/`

- **21-25, één drill:** Koen 5 van 5, script 5 van 5, netwerk (seed 0) 1 van 5. Het netwerk vergat de furnace of
  deed niets
- **21:** Koen zet de drill op 4 tegels erts, het script op 2. Zo gaat hij twee keer zo lang mee voor één belt
- **23:** furnace vlak achter de drill. Rechtgezet in F94: dat spaart geen inserter uit, zijn eindlijn heeft er 2

| Veld | Drills | Furnaces | Inserters naar de chest | Platen per minuut |
|---|---|---|---|---|
| 26 | 4 | 2 | 1 | 39 (19 met te weinig coal) |
| 27 | 6 | 6 | 2 | 77 |
| 27, uitgebreid met 2 splitters | 6 | 6 | 4 | **89** |

- **Afgeleid:** één burner inserter van belt naar chest doet ± 39 per minuut. In 27 kunnen de drills 90 geven,
  en met 4 inserters komt daar 89 van aan: de twee inserters remden
- **Zo meten (Koen):** eerst chest, furnaces en belts leegmaken en de lijn laten vollopen. Zonder dat
  gaf dezelfde opstelling 118, door opgespaarde platen
- Gemeten over 60 en 55 seconden speltijd, de uitgebreide 27 over 120 seconden, telkens één keer

## F93 — Het script bouwt volgens de regels van Koen (DEC-39 tot 43)

**2027-01-01** · script voor en na op dezelfde seeds, 1371 tests geslaagd · prijzen in `tasks/line.py`

- Alle 3.440 opdrachten opgelost: 2.620 in L1 trede 1 tot 5, 640 met staal of bricks, 180 moeilijke. Minder acties, bijvoorbeeld 4,95 → 4,27 in trede 5
- **Koens oefeningen:** 9, 10, 12, 13, 14 en 17 op exact zijn tegels; 4 doet niets. Nog anders: 5 heeft
  meer bochten, 15 gaat bovenlangs, 16 herstelt de oude lijn met 4 bochten
- **Volle chest:** niets doen is juist. De test maakt hem eerst leeg
- **Niet meer vergelijkbaar:** alle beloningen van vóór deze meting, en elk slaagpercentage met
  `chest_full` erin

## F94 — L2 trede 1 tot 4: het script bouwt alles vanaf nul, het netwerk mist de furnace

**2027-01-01** · `python -m tasks.build measure --step 1..4`, seeds vanaf 600.000, zelfde velden voor iedereen ·
netwerk = `l1-assemblers` seed 0, nooit op L2 geoefend, op de oude regels getraind (één seed, dus een aanwijzing)

| Trede | Velden | Script | Willekeurig | Niets doen | Netwerk: erts, coal, stone | Netwerk: platen |
|---|---|---|---|---|---|---|
| 1 | 200 | 200 | 0 | 0 | 121 van 124 | 34 van 76 |
| 2 | 200 | 200 | 0 | 0 | 122 van 133 | 0 van 67 |
| 3 | 200 | 200 | 0 | 0 | 128 van 133 | 0 van 67 |
| 4 | 300 | 300 | 0 | 0 | 96 van 198 | 0 van 102 |

- Het script had geen aanpassing nodig. Gemiddeld 3,4 / 7,2 / 7,1 / 12,9 acties, geen nutteloze gebouwen.
  Nagemeten op 60 andere velden van trede 4 (vanaf 700.000): 60 van 60
- **Platen:** in trede 1 verloor het netwerk alle 42 velden waar de furnace ontbrak, en won het alle 34 waar
  ze er nog stond
- **Koens 21 tot 25:** zelfde plaats voor de drill in 4 van 5. Script 1 tot 2 belts zuiniger in 22, 24 en 25, gelijk in 21
  en 23. In 23 heeft Koens eindlijn 2 inserters, net als het script: de furnace achter de drill spaart er geen uit
- **Wijkt nog af van Koens regels:** drill half op erts in 4 van 60 velden (spaart drie belts), en onder een
  hindernis door in 17 van 120 velden waar een even korte lijn ernaast kon
- **Niet getest:** echte kaarten, andere seeds van het netwerk

## F95 — Netwerk 1 haalt alle grenzen met de regels van Koen, ook bij groepen assemblers

**2027-01-02** · `learn.maps --name l1-rules`, 3 seeds, 2 rondes · gemeten met `learn.evaluate --on validation
--first 3000`, velden die nergens voor gebruikt zijn · uitkomsten in `runs/results-2027-01-02/`

| Geslaagd | Willekeurig | Script | Seed 0 | Seed 1 | Seed 2 |
|---|---|---|---|---|---|
| Grasveld, trede 2 (1600) | 117 | 1600 | 1591 | 1595 | 1596 |
| Echte kaarten, trede 3 (1200) | 107 | 1200 | 1199 | 1199 | 1199 |
| Assemblers, trede 5 (800) | 111 | 800 | 797 | 786 | 782 |
| - groep assemblers (200) | 0 | 200 | 197 | 186 | 183 |
| **Samen (3600)** | 335 | 3600 | **3587** | **3580** | **3577** |

- **Geslaagd:** de grens was 95% samen en 90% per fout, elke seed. De laagste is 91,5% (groep, seed 2). Geen fout: 100%
- **Koens oefeningen 12 tot 17:** 6, 6 en 4 van 6; het oude netwerk 0 van 6. Seed 2 verliest 13 en 15
- **De 60 groepen waar die uit kwamen:** 57, 54 en 53; script 60. De velden 2900118, 2900142 en 2900147
  verliest elke seed
- **Niet apart gemeten:** twee fouten tegelijk (trede 4) en de testseeds

## F96 — Het netwerk bouwt één lijn vanaf nul, ook voor platen (één seed)

**2027-01-02** · `learn.nothing --base runs/l1-one-drill --seeds 0`, start van F95 seed 0, 2 rondes, 2,2 uur ·
gemeten met `learn.evaluate --step 6..9 --on validation --first 3000`, velden die nergens voor gebruikt zijn ·
uitkomsten in `runs/results-2027-01-02/l2/`

| Geslaagd | Willekeurig | Script | Vóór de training | Erna |
|---|---|---|---|---|
| Trede 1: twee of drie stukken weg (200) | 0 | 200 | 152 | **200** |
| Trede 2: enkel drill en chest (200) | 0 | 200 | 130 | **200** |
| Trede 3: enkel ore en chest (200) | 0 | 200 | 124 | **200** |
| Trede 4: met een hindernis (600) | 0 | 600 | 284 | **588** |
| - groep assemblers (100) | 0 | 100 | 46 | 93 |
| Alle platen (407) | 0 | 407 | 23 | **400** |
| Alle erts, coal en stone (793) | 0 | 793 | 667 | **788** |

- **Grenzen van L2 gehaald door deze seed:** 99,0% samen (grens 95%), platen 98,3% en erts 99,4% (grens 90%)
- **Herstellen niet verleerd:** 3.596 van 3.600 op de velden van F95, vóór deze training 3.587
- **Even zuinig als het script** in trede 1 tot 3: zelfde gemiddelde beloning
- **Koens velden 21 tot 27:** 7 van 7, met evenveel acties en beloning als het script. Wel telkens één lijn; het
  rekent nog niet hoeveel drills en furnaces er nodig zijn
- **Nog niet bewezen:** één seed, geen echte kaarten, testseeds niet gebruikt
