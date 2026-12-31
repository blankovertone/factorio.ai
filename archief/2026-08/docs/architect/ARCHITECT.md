# Architect, blok-ontwerper en builder — drie lagen met één taak elk

**Status:** ontwerpvoorstel, niets van gebouwd. Geschreven 2026-08-12 naar
aanleiding van Koens opsplitsing: een alziend oog dat de boom kent, een laag
eronder die weet hoe een blok er het best uitziet, en een builder die
opdrachten uitvoert.

**Verhouding tot [`PLANNER.md`](PLANNER.md):** dat document stelde twee lagen
voor (planner + policy). Dit document splitst de onderste laag in tweeën en
verandert daarmee het abstractieniveau van de agent: van tegels naar blokken.
Dat is de wijziging die de rest mogelijk maakt.

**Voorgangers in de praktijk:** Koen heeft dit in Factorio 1.1 gedraaid,
gericht op het volledig uitbouwen van science. Zie §2b — die opzet is het
belangrijkste ontwerpbewijs in dit document en hij is **eenvoudiger** dan wat
hieronder aanvankelijk stond.

---

## Conclusie eerst

| laag | weet | beslist | leert |
|---|---|---|---|
| **1. Architect** | de hele receptenboom, alle rates, de kaart op grof niveau | wát er nodig is, hoevéél, en in welke regio | nee — LP over een DAG |
| **2. Blok-catalogus** | wat één product nodig heeft aan in- en uitvoer | níéts — de blokken liggen vast (§2b) | nee; zoeken pas als een blok ontbreekt (§3) |
| **3. Builder** | alleen de opdracht die hij krijgt | waar precies, en hoe de verbinding loopt | ja — of routing-algoritme |

De sleutel is dat laag 1 nooit iets van geometrie hoeft te weten en laag 3
nooit iets van recepten. Dat kan alleen als een blok zich naar buiten toe
voorstelt als een klein contract: footprint plus poorten. Dat contract is het
belangrijkste artefact van dit hele ontwerp (§5).

---

## 1. Waarom deze opzet en niet de huidige

De huidige agent kiest per beurt één tegel en één entiteit. Dat heeft twee
gevolgen die niet opgelost worden door langer te trainen:

- **Elke nieuwe entiteit vermenigvuldigt de actieruimte.** Underground,
  splitter, long-inserter en pomp voegen elk acties toe aan *elke* cel.
- **Elke nieuwe situatie vroeg tot nu toe een nieuw observatiekanaal of een
  hyperparameter.** F37 (dynamisch masker), F41 (doelkanaal), F53
  (`ent_coef`), F55 (richtingkanalen) — twaalf sessies lang was elke trede een
  ontwerpingreep van ons, niet een ontdekking van het systeem.

Op blokniveau verdwijnen beide. Ondergrondse belts, splitters en long-inserters
zitten *in* een blok en zijn daar het resultaat van een zoekopdracht, niet van
gedrag dat geleerd moet worden. De builder kiest uit tientallen acties per
beurt in plaats van duizenden. En veertien lagen diep is dan geen veertien keer
moeilijker: het is dezelfde handeling herhaald, waarbij de boom bepaalt welk
blok aan de beurt is.

Wat blijft staan uit het huidige werk: de simulator, de meetdiscipline (vloer,
plafond, seeds), `ScriptedAgent` als bovengrens, en F1–F58 als verslag.

---

## 2. Laag 1 — de architect (het alziend oog)

**Invoer:** een einddoel (`1 rocket`, of `science pack 1 op 30/min`), de
receptenboom, en een grove kaart: waar liggen de ertsvelden, waar is water,
waar staat al iets.

**Uitvoer:** een geordende lijst blok-opdrachten met regio en rate.

```
BlockOrder(product="green_circuit", rate=15.0, regio=K,
           invoer=[("iron_plate", 15.0), ("copper_plate", 22.5)])
```

**Hoe het werkt.** Backward chaining vanaf het einddoel over de DAG, met
vraag-aggregatie: plate gaat naar gear én naar chip, dus de benodigde
plate-rate is de **som over alle afnemers**. Dat is precies waarom een
sequentiële keten ("x naar y, dan y naar z") niet volstaat en waarom er een
laag boven de builder moet zitten. Het resultaat is een lineair stelsel met
een exacte oplossing — geen zoekprobleem, geen leren.

**Wat de architect niet doet:** hij bepaalt geen enkele tegel. Hij weet niet
hoe een green-circuit-blok er vanbinnen uitziet en hoeft dat nooit te weten.

---

## 2b. Hoe dit in het echte spel gewerkt heeft

Dit is geen schets: Koen heeft deze opzet in Factorio 1.1 gedraaid, met
science volledig uitgebouwd als doel. De opzet was **eenvoudiger dan §2 en §3
hierboven**, en dat is het belangrijkste ontwerpsignaal in dit document.

| onderdeel | hoe het opgelost was |
|---|---|
| de blokken | een vast **blueprint-boek**, door mensen ontworpen. Geen synthese |
| de bouw | **construction drones** — er was geen agent die tegels legt |
| de volgorde | **demand-pull**: wat gevraagd maar niet geleverd wordt, is het volgende blok |
| de plaatsing | een **spiraal naar buiten** vanaf een controleveld in het midden |
| het transport | de stations **requesten** hun invoer — logistiek, geen handmatig geroute belt |

De keten in de praktijk: veld 1 is het controleveld · veld 2 zijn de
science-stations, die alle kleuren requesten · dus zijn red en green science
nodig · die vragen ijzer en koper · dus is er een mijnveld met die ertsen
nodig. Elke onvervulde vraag wijst de volgende build aan, tot alles staat.

### Drie dingen die dit verandert aan het ontwerp hierboven

1. **De architect hoeft niet vooruit te rekenen.** Demand-pull herplant
   zichzelf: je kijkt wat er nu ontbreekt in plaats van de hele boom vooraf op
   te lossen. Dat maakt §5's `Melding` deels overbodig — de terugkoppeling
   *is* de toestand van de wereld, en dat is precies de bouwsteen die in elk
   eerder ontwerp ontbrak.
2. **De regio-toewijzing is een regel van één zin**, geen facility-layout-
   optimalisatie: spiraal naar buiten vanaf het centrum. Bewezen in de
   praktijk, en oneindig veel goedkoper dan wat §2 er eerder van maakte.
3. **Transport liep via requests, niet via geroute belts.** De versie die
   werkte, omzeilde het routing-probleem grotendeels. Onze sim kent alleen
   belts — wij lossen dus al twaalf sessies de moeilijkste transportvariant
   op. Zie Q21.

---

## 3. Laag 2 — de blok-catalogus, en pas daarna een ontwerper

**Eerst de catalogus.** §2b laat zien dat een vast boek met door mensen
ontworpen blokken volstond om science volledig uit te bouwen. Dat is de
goedkoopste versie van deze laag en hij is bewezen: leg de blokken vast, meet
hun doorvoer één keer in de sim, klaar. Begin daar.

**Zoeken pas als de catalogus tekortschiet** — als een blok ontbreekt, niet
past in de beschikbare ruimte, of de gevraagde rate niet haalt. Dan komt de
afweging terug die Koen benoemde: *"test wat de beste opzet is om deze te
bouwen met belts of rechtstreekse inserts van assembler naar assembler."*
Dat is een echte afweging zonder tabel-antwoord:

- **Belts tussen assemblers** kosten ruimte maar schalen naar veel machines.
- **Directe inserter-koppeling** is compacter maar begrenst de doorvoer op de
  swing-tijd (`inserter_ticks`, nu 18).

Welke wint hangt af van de gevraagde rate, de beschikbare ruimte en van welke
kant de invoer binnenkomt. Dat is per situatie anders, dus opzoeken kan niet —
je moet kandidaten genereren en meten.

### En daar ligt de sim al klaar

`factosim` draait N werelden tegelijk als extra array-dimensie; 4096 werelden
kosten evenveel numpy-calls als één. Dat is gebouwd als RL-rolloutmachine,
maar het is minstens zo geschikt als **evaluator van kandidaat-layouts**:

```
genereer 4096 varianten van een blok
  -> zet elke variant in één van de 4096 werelden
  -> draai 1200 ticks
  -> lees per wereld de uitvoer af
  -> kies de variant die de rate haalt in de kleinste footprint
```

Geen gradient, geen training, seconden werk. Dit is waarschijnlijk het
waardevolste hergebruik van alles wat er staat.

**Zoekruimte.** Voor kleine blokken kan het uitputtend (aantal machines ×
oriëntatie × belt-of-inserter × poortzijde). Wordt dat te groot, dan
simulated annealing of CP — en pas als een heuristiek aantoonbaar tekortschiet
is er een reden om hier iets te leren.

**Uitvoer:** een blueprint met een poortcontract, plus de gemeten doorvoer.
Een blok dat de gevraagde rate niet haalt, komt er niet uit — dan meldt deze
laag dat terug aan de architect (§5).

---

## 4. Laag 3 — de builder

Krijgt concrete opdrachten: *plaats dit blueprint op deze plek*, *verbind
poort A met poort B*, *voer twee lijnen naar regio K en L*.

Twee bouwstenen:

- **Plaatsen.** Blueprint met bekende footprint op een vrije plek in de regio.
  Botsingsdetectie en oriëntatie, verder weinig.
- **Verbinden.** Van poort naar poort een belt-route zoeken, om obstakels
  heen, met ondergrondse belts waar dat moet en splitters waar lijnen samen-
  of uiteengaan. Dit is maze routing met congestiekosten — hetzelfde probleem
  als draadroutering in chipontwerp, en daar bestaan algoritmes voor (A\* met
  congestie, rip-up-and-reroute).

**Waar RL eventueel binnenkomt.** Als het routing-algoritme aantoonbaar
vastloopt op situaties die vaak voorkomen. Dan is de leeropgave klein en goed
gedefinieerd, met een oplosser als leraar — en F44 laat zien dat het netwerk
de oplossing van een oplosser kan overnemen (100 % accuracy via gedragskloning
op afstanden waar PPO nul scoorde). **Niet als startpunt.**

---

## 5. De koppelingen — het belangrijkste stuk

Als deze drie datastructuren kloppen, kunnen de lagen los ontwikkeld en los
getest worden. Kloppen ze niet, dan lekt elke laag in de andere en is er niets
gewonnen.

```python
@dataclass(frozen=True)
class Port:
    item: int          # ORE, PLATE, ...
    rate: float        # items per seconde
    zijde: int         # 0=noord 1=oost 2=zuid 3=west
    offset: int        # tegel langs die zijde, vanaf de hoek

@dataclass(frozen=True)
class BlockSpec:
    product: str
    h: int; w: int                 # footprint
    invoer: tuple[Port, ...]
    uitvoer: tuple[Port, ...]
    tegels: np.ndarray             # (h, w) entiteit + richting: de blueprint
    gemeten_rate: float            # wat de sim ervan maakte, niet wat we hoopten

@dataclass(frozen=True)
class BuildOrder:
    soort: str                     # "plaats" | "verbind"
    blok: BlockSpec | None
    regio: int
    van: tuple | None              # (blok_id, poort_index)
    naar: tuple | None

@dataclass(frozen=True)
class Melding:                     # laag N -> laag N-1
    order: BuildOrder
    gelukt: bool
    reden: str                     # "past_niet" | "geen_route" | "te_traag"
    gemeten_rate: float
```

`Melding` is de pijl terug omhoog, en dat is het deel dat in geen enkel
ontwerp tot nu toe bestaat. Zonder afgesproken faalredenen kan de architect
niet herplannen en is de koppeling eenrichtingsverkeer.

**Eis die er nu al in moet:** een blok moet kunnen groeien. Verdubbelt de
vraag naar green circuits later, dan mag dat geen volledig nieuw blok met
nieuwe poorten worden. Uitbreidbaarheid achteraf inbouwen is duurder dan hem
nu meenemen.

---

## 6. Welke code er nodig is

| module | doet | soort werk |
|---|---|---|
| `factosim/tree.py` | receptenboom als DAG, rates, backward chaining met vraag-aggregatie | nieuw, klein, puur rekenen |
| `factosim/blocks/spec.py` | `Port`, `BlockSpec`, `BuildOrder`, `Melding` | nieuw, tientallen regels |
| `factosim/blocks/catalogus.py` | de vaste blokken met hun poortcontract — het blueprint-boek uit §2b | nieuw, met de hand gevuld |
| `factosim/blocks/evaluate.py` | blokken (of kandidaten) batched in `FactoSim` draaien en hun rate meten | nieuw, maar leunt volledig op wat er staat |
| `factosim/blocks/search.py` | kandidaat-layouts genereren — **pas nodig als de catalogus tekortschiet** | uitgesteld |
| `factosim/architect.py` | demand-pull: wat is gevraagd en niet geleverd → volgende `BuildOrder`; spiraalplaatsing | nieuw, klein |
| `factosim/builder/route.py` | poort-naar-poort routing met undergrounds en splitters | nieuw, bekend algoritme |
| `factosim/builder/place.py` | blueprint plaatsen, botsing en oriëntatie | nieuw, klein |
| `factosim/sim.py` | uitbreiden (§7) | bestaand, wijzigt |
| `factosim/env.py`, `train/` | blijft staan, wordt niet meer uitgebreid | bestaand, bevroren |

Wat **hergebruikt** wordt en niet opnieuw geschreven hoeft: de simulator zelf,
de plaatsingsregels, `render.py` voor debug, de HTML-trace, de testinfra-
structuur, en de werkwijze rond vloer/plafond/seeds.

Wat **vervalt** als actieve lijn: de tegel-voor-tegel actieruimte en de
B/C/G/H/I-ladder. Niet weggooien — afsluiten in `FINDINGS.md` zodat de
metingen bruikbaar blijven.

---

## 7. Wat de sim nu mist

Vandaag (`sim.py:17-83`): 7 entiteitstypes (drill, belt, inserter, furnace,
assembler, chest), 5 items (ore, plate, gear, coal), 2 recepten, geen
undergrounds, geen splitters, geen fluids, geen stroomnet (alleen brandstof
in de furnace), grid van 12×12 tot 16×16.

Wat dit ontwerp minimaal extra vraagt:

1. **Splitter en underground belt** — zonder die twee is routing rond
   obstakels niet realistisch, en het zijn de bouwstenen van elke bus.
2. **Meer recepten en items** — de boom is nu drie lagen (`ore → plate →
   gear`). Green circuit vraagt copper, dus minstens een tweede erts-soort.
3. **Grotere borden** — een blok van 15 assemblers past niet op 12×12. De
   critic zit nog aan het bordformaat vast (`ppo.py:118`), maar dat raakt
   alleen de RL-lijn; de sim zelf is bordonafhankelijk.
4. **Later, niet nu:** fluids, stroomnet, onderzoek.

Elke wijziging aan `sim.py` heeft een test — dat blijft gelden.

---

## 8. De eerste toets

Niet de hele boom, en niet de blok-synthese. §2b wijst een goedkopere en
bewezen eerste toets aan: **de demand-pull-lus met een catalogus van drie
blokken met de hand**, op de sim die er nu al staat.

> **Doel: "ik wil GEAR."** De architect ziet dat gear plate vraagt en dat
> plate ore vraagt, plaatst het gear-blok, ziet dat de invoer niet geleverd
> wordt, plaatst het plate-blok, ziet dat dát ore vraagt, plaatst het
> mijnblok — spiraal naar buiten — en stopt als er niets onvervuld meer is.
> Aan het eind draait de sim en komt er gear uit.

Dat toetst in één keer de drie dingen die in Koens echte opzet het werk deden:
de demand-pull-volgorde, de spiraalplaatsing en het poortcontract. Geen GPU,
geen training, en het is groen of rood.

De blok-synthese uit §3 (kandidaten genereren en batched evalueren) is de
tóets daarna, en alleen als de vaste catalogus tekortschiet.

Groen: er ligt een `BlockSpec` waarvan we wéten dat hij `x` gear/s levert bij
deze invoer, gevonden door zoeken en niet door ons. Dan is laag 2 bewezen en
is de rest herhaling op een grotere boom.

Rood: dan weten we dat op het kleinste denkbare blok, en niet na een half
ontwerp.

Kosten: geen GPU. Dit is "meet eerst, bouw daarna" toegepast op de aanname
waar dit hele ontwerp op rust.

Daarna pas de tweede toets: de architect uit "ik wil GEAR" zelf de blokken en
aantallen laten afleiden die nu met de hand in `tasks.py` staan
([`PLANNER.md`](PLANNER.md) §8).

---

## 9. Wat dit ontwerp níét oplost

- **Herplannen bij falen.** `Melding` definieert het contract, maar wát de
  architect doet bij "past niet" is een open probleem: ander gebied, meer
  parallel, andere volgorde. Dit is het grootste risico van het ontwerp.
- **De tijdsas.** Een base groeit: ertsvelden raken op, vraag verdubbelt,
  blokken moeten uitbreiden. Alles hierboven beschrijft één bouwronde.
- **Verkenning en terrein.** De architect krijgt de kaart aangereikt; wie hem
  in kaart brengt is niet beschreven.
- **Onderzoek.** Zolang alle technologie ontgrendeld is, is de boom statisch en
  is de architect een middag rekenwerk. Onderzoek maakt de boom
  tijdsafhankelijk en dat is een tweede probleem bovenop het eerste.
- **Biters.** Buiten scope, en dat is de enige plek in het hele spel waar een
  tegenstander zich aanpast.

---

## 10. Open vragen

- **Q16 — Is de builder een algoritme of een policy?** Routing is een opgelost
  probleem in de literatuur. Als het antwoord "algoritme" is, dan zit er in dit
  hele ontwerp geen enkel neuraal netwerk meer, en dan verandert het einddoel
  van het project. Dat moet expliciet, niet stilzwijgend.
- **Q17 — Alle technologie ontgrendeld?** Voorstel: ja, tot de raket staat.
  Dat maakt de boom statisch.
- **Q18 — Wat is de eenheid van een regio?** Vaste rechthoeken op een raster,
  of vrije gebieden uit de kaart? Dit bepaalt hoe moeilijk de regio-toewijzing
  wordt.
- **Q19 — Blijft `env.py` bestaan?** Onder dit ontwerp heeft de RL-wrapper geen
  gebruiker meer. Bevriezen of verwijderen is een keuze met gevolgen voor de
  reproduceerbaarheid van F1–F58.
- **Q20 — Waar komt de kaart vandaan?** Willekeurig gegenereerd in de sim, of
  geëxporteerd uit een echte Factorio-save? Het tweede maakt validatie tegen
  het spel mogelijk maar vraagt de mod-route uit fase 5.
- **Q21 — Belts of requests als transport?** De opzet die in het echte spel
  werkte (§2b) liet stations hun invoer *requesten*: logistiek of treinen,
  geen geroute belt. Onze sim kent alleen belts en dat is de moeilijkste
  variant. Een `chest` met een request-veld erbij zou het routing-probleem
  grotendeels laten verdampen — maar het is ook een stap weg van wat we tot nu
  toe gemodelleerd hebben. Dit is de zwaarste open vraag van dit document.

---

*Zie ook: [`PLANNER.md`](PLANNER.md) (de tweelaagsversie waar dit uit volgt),
[`ARCHITECTURE.md`](ARCHITECTURE.md) (hoe de sim werkt),
[`FINDINGS.md`](FINDINGS.md) (de metingen achter §1),
[`ROADMAP.md`](ROADMAP.md) (fasering).*
