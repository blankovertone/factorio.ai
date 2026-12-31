# Beslissingen en open vragen

DEC-01 t/m DEC-26 en Q1 t/m Q21 (augustus): `archief/2026-08/.context/decisions.md`.

## Open vragen


## Beslissingen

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
- **Een volle chest wordt leeggemaakt**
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
