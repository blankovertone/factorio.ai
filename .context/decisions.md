# Beslissingen en open vragen

DEC-01 t/m DEC-26 en Q1 t/m Q21 (augustus): `archief/2026-08/.context/decisions.md`.

## Open vragen


## Beslissingen

### DEC-46 · 2027-01-02 · Red science: stroom krijgt de AI, coal leert ze in een tweede stap

**Beslissing (Koen):**

- **Wij zetten de labs en het stroomnet** op de kaart en sluiten alles aan. Zelf een stroomnet
  bouwen is een aparte, latere leertaak
- **Het stroomnet bestaat uit substations** in een vast raster dat het hele bouwterrein dekt. Voor de
  AI zijn dat gewoon gebouwen die er al staan, zoals de assemblers in L1
- **De AI bouwt al de rest**, van de ore velden tot science in de labs
- **Coal:** eerst voorzien wij die overal. Daarna leert de AI ze zelf aanvoeren naar wat ze nodig heeft,
  minstens de furnaces

### DEC-45 · 2027-01-02 · Het doel halen telt, niet hetzelfde bouwen als het script

**Beslissing (Koen):** anders bouwen dan het script is niet erg, zolang het einddoel gehaald wordt.
Mooier bouwen komt later, als meerdere lijnen samen moeten werken, zoals bij red science.

**Uitwerking:** geslaagd blijft "het juiste product komt toe". Hoe vaak het netwerk hetzelfde
antwoordt als het script is enkel een hulpcijfer.

### DEC-44 · 2027-01-01 · Eén drill staat op de beste plek, en L2 trainen mag

**Beslissing (Koen):**

- **Zet je maar één drill, dan komt hij op de plaats met de hoogste opbrengst.** Belts sparen is
  daar geen reden voor minder erts. Later, als je een heel erts-veld zo efficiënt mogelijk vult, mag een
  drill wel half op erts staan
- **Onder een hindernis door in een rechte lijn heeft de voorkeur**, ook als een even korte lijn
  ernaast kan. Enkel als het er niet onderdoor kan, gaat het er langs (bevestigt DEC-41)
- **L2 trede 1 tot 4 mag één netwerk trainen**, maar alleen als de metingen van netwerk 1
  goed zijn. Anders eerst dat oplossen

### DEC-43 · 2027-01-01 · Bouwen zoals een printplaat

**Beslissing (Koen), vaste regels voor belts:**

- **Een underground is enkel zo lang als nodig.** Hij begint en eindigt vlak tegen de
  hindernis. Later komen op de vrije belts inserters die de assembler vullen
- **Zo weinig mogelijk bochten** (zie ook DEC-41)

**Aanleiding:** oefeningen 12, 13 en 14. Het script maakt een underground nu zo lang
mogelijk, omdat dat één belt uitspaart.

### DEC-42 · 2027-01-01 · De oude lijn blijft werken tot de nieuwe klaar is

**Beslissing (Koen):** bouw eerst de nieuwe lijn, leid dan pas om, en ruim als laatste op.
Anders verlies je mogelijk erts of ander materiaal dat nog op de belt ligt.

**Netjes opruimen (Koen):** een belt met items erop kan je eerst draaien tot hij leeg is, en
dan pas weghalen. Koen noemt dit een mogelijkheid, geen vaste regel.

**Aanleiding:** zijn oefeningen 5 en 13 (`runs/koen-plays/`). Het script haalt nu eerst weg.

### DEC-41 · 2027-01-01 · Onder een hindernis door als het kan, in een rechte lijn

**Beslissing (Koen):** kan je er in één keer onderdoor, dan ga je eronder en blijft de lijn
recht. Is het te breed, dan ga je eromheen. Op lange stukken zo weinig mogelijk bochten.

**Waarom nieuw:** dit verfijnt DEC-34, waar gewone belts op vrije grond altijd voorgingen.
Aanleiding: in oefening 9 legde Koen 2 undergrounds, het script een omweg van 7 acties.

**Later (Koen):** weinig bochten op lange stukken is voor een volgende testsessie.

### DEC-40 · 2027-01-01 · Een volle chest is geen probleem

**Uitleg (Koen):** een chest is een buffer, of een ophaalplaats voor speler en robots. Is hij
vol, dan ontstaat er een wachtrij op de belt. Dat is normaal.

**Nog open (Koen):** de fout `chest_full` uit L1 halen, of omdraaien tot "niets doen is juist".
Ze vervangt dan DEC-31.

### DEC-39 · 2027-01-01 · Belt naar belt gaat zonder inserter

**Beslissing (Koen):** een belt sluit aan op een belt met een belt, splitter of underground.
Een inserter tussen twee belts is enkel voor speciale gevallen.

**Vaststelling:** het script zet er zelf een tussen in 14 van 40 situaties met een brede
hindernis, en het netwerk doet dat na. Oorzaak: een belt draaien kan niet in één actie, dus is
weghalen en opnieuw leggen (0,0075) net duurder dan een inserter met steenkool (0,007).

**Nog open (Koen):** `place` een bestaande belt laten draaien of vervangen. Dan kost de bocht 0,0055.

### DEC-38 · 2027-01-01 · Kliffen uit op onze kaarten

**Beslissing (Koen):** nieuwe kaarten krijgen geen kliffen meer. Ze staan vaak in de weg, en
opruimen kan pas veel later in het spel (cliff explosives).

**Uitwerking:** de kliffouten vallen weg uit L1 trede 3 en 4. Het grasveld houdt zijn
kliffen, zodat F80 en F81 vergelijkbaar blijven. De 310 oude kaarten blijven in `runs/lands`,
de nieuwe staan in `runs/lands-no-cliffs`. De kaarten waarop Koen al meekijkt, zijn niet gewijzigd.

### DEC-37 · 2027-01-01 · Assemblers als hindernis, eenvoudig beginnen

**Beslissing (Koen):** oefenen met assemblers in de weg op het grasveld, eerst één en dan
meer. Gebouwen van iemand anders blijven staan. Eronder of eromheen is allebei goed, als het
product maar aankomt.

**Waarom:** het netwerk struikelt over de grillige vorm van kliffen, niet over de klif zelf
(F84). Verspringende assemblers geven zulke vormen.

### DEC-36 · 2026-12-31 · Uitgangspunten voor balancers en ore-veld

**Beslissing (Koen):**

- **Eerst de 2 naar 2 balancer, dan het ore-veld**, want dat heeft een splitter nodig
- **Een hele rij plaatsen mag één actie zijn**, eventueel gebouwd aan één stuk per tick
- **Een balancer verdeelt ook gelijk als er een belt dicht is:** van 3 uitgangen met
  1 dicht krijgen de andere 2 evenveel. Onze ontwerpen halen dat nog niet altijd (F75)

De leertaken zelf schrijven we nog uit; Koen keurt ze goed vóór we bouwen.

### DEC-35 · 2026-12-31 · Staal is eerst een examen, bricks ook

**Beslissing (Koen):** we trainen nog niet op staal, maar toetsen er eerst op. Koen
stelde ook stone bricks voor.

**Uitwerking:** twee treden. Bricks zijn een nieuw product met een bekende keten (één
furnace, 2 stone per brick). Staal is een nieuw product met een nieuwe keten (twee
furnaces). We rapporteren het resultaat, zonder grens om te slagen.

### DEC-34 · 2026-12-31 · Omweg met gewone belts

**Beslissing (Koen):** op vrije grond legt de AI gewone belts om het water of de
klif heen. Een underground belt dient om ergens onderdoor te gaan, vooral als
lijnen elkaar kruisen. Eén tegel overbruggen is duur, maar soms nodig.

**Uitwerking:** het script koos undergrounds omdat een actie veel zwaarder telde
dan materiaal. We verlagen de prijs van een actie, zodat het uit de beloning
volgt en geen aparte regel is. Een poging krijgt 30 acties in plaats van 20, en
alleen wat de AI toevoegt kost materiaal of brengt iets op (F72).

### DEC-33 · 2026-12-31 · Tussenstap: een keten bouwen vanaf nul

**Beslissing (Koen):** tussen herstellen (stap 4) en de beste opzet ontwerpen
(stap 4B) komt een leertaak waarin er telkens minder al staat, tot alleen de ore
en de chest er zijn.

**Waarom:** herstellen leert niet vanzelf een hele keten bouwen. Op een leeg veld
kan de AI niet afkijken van wat er al staat.

### DEC-32 · 2026-12-31 · De AI kent de recepten

**Beslissing (Koen):** de AI mag de recepten kennen: wat waarvoor nodig is, in
welke machine, en hoeveel tijd het kost. Dat laatste is vooral handig voor het
optimaliseren later.

**Uitwerking:** recepten, snelheden en bouwkost komen uit het spel zelf en zijn
invoer, geen vaste regels in het netwerk. Zo kan een nieuw product werken zonder
alles opnieuw te leren. De volgorde van bouwen geven we niet cadeau.

### DEC-31 · 2026-12-31 · Leertaak 1: verspilling kost punten, en het plan voor het netwerk

**Beslissing (Koen):**

- **Enkel de chest uit de opdracht telt**
- **Verspilling geeft minpunten.** Alles kost materiaal; je mag niet zomaar overal
  iets zetten in de hoop dat het lukt. Een nutteloze drill mag blijven staan, maar
  dat kost punten
- **Er komen brede hindernissen bij** waar de AI omheen moet, water en kliffen
- **Een volle chest krijgt een afvoer:** een inserter die de items eruit haalt en
  in een andere chest of op een belt legt. Zomaar leegmaken bestaat niet in het
  spel; dit vervangt "leeggemaakt" in DEC-28
- **Plan voor het netwerk:** het script speelt voor, het netwerk doet na op een
  kaart van 32×32 tegels, speelt daarna zelf terwijl het script verbetert, en pas
  dan RL. Toetsen op nieuwe situaties, per fout, 3 seeds

### DEC-30 · 2026-12-31 · Trainen in het echte spel

**Beslissing (Koen):** zoveel mogelijk in het echte spel trainen, tenzij dat op
een bepaald moment enorm veel extra code vraagt. Dit beantwoordt Q22.

**Waarom:** het is snel genoeg voor kleine fabrieken (F63) en de regels kloppen
altijd. Opnieuw bekijken als grote fabrieken te traag worden.

### DEC-29 · 2026-12-31 · Elke opdracht is een eindpunt

**Beslissing (Koen):** we zeggen wat er aan het einde nodig is, hoeveel en/of
hoe snel. De AI werkt daarnaartoe en bepaalt zelf wat ervoor nodig is.

- **Opbouw:** één lab continu laten werken op red science, dan green science
  erbij in balans, uiteindelijk bv. 1 raket per 5 minuten
- **Het eindpunt is waar mogelijk een science**, tot de raket
- **Stroom is een aparte leertaak**, met een stoomcentrale
- **Optimaal** telt ook bouwkost, plaats en doorvoer mee
- **100.000 ore:** zo snel mogelijk verwerken tot de meeste red science, dus
  zonder vaste tijdslimiet. Hoe we dat in één score gieten, staat in todo 5.6c

### DEC-28 · 2026-12-31 · Eerste leertaak: "Wat ontbreekt er?"

**Beslissing (Koen):** de AI herstelt een kleine fabriek met een fout erin.
Koen gaf de meeste fouten, met hindernissen erbij (boom, water, klif). Volledige
taak: `docs/leertaken/L1-wat-ontbreekt-er.md`.

- **De AI mag de status van het spel zien** ("no fuel"), net als een speler
- **Een volle chest wordt leeggemaakt** (vervangen door DEC-31)
- **Zowel erts als plaat kan een succes zijn.** Uitwerking door Claude: het telt
  als het bij de opdracht past, anders loont het om de furnace over te slaan

### DEC-27 · 2026-12-31 · Nieuwe start: eerst het echte spel, dan een script, dan het netwerk

**Beslissing (Koen):** opnieuw beginnen met de basis en telkens zwaarder maken.

- **Het einddoel blijft een neuraal netwerk** dat Factorio 1.1 zelfstandig
  speelt. Dat beantwoordt Q16: scripts zijn meetlat en leraar, niet het
  eindproduct.
- **Het netwerk moet zelf bouwen en weten waarom iets nodig is.** Blueprints
  zijn een versneller, geen vervanging.
- **Beginnen met rechtstreeks plaatsen**, zonder lopen of craften. Die regels
  komen er stap voor stap bij.
- **De verbinding met het spel komt eerst**, niet pas in fase 3 en 5.

**Waarom:** in augustus is er nooit tegen het echte spel getest, en leerde de
agent hoe hij A met B verbindt, niet waarom.

**Nog open:** trainen in het echte spel, offline, of allebei (todo stap 3).
Q17–Q21 horen bij het ontwerp van augustus en worden pas opnieuw bekeken als
een stap ze nodig heeft.

**Alles van augustus is oud materiaal (Koen, 2026-12-31):** hoogstens
referentie. Dat geldt voor `factosim/`, `architect/`, de ladders en de oude
docs. Nieuwe code bouwt er niet op verder.

**Werkwijze:** `docs/werkwijze/WERKWIJZE.md` geldt voortaan in dit project.
