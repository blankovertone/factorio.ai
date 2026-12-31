# Architectuur — factosim

**Bron voor:** simulator-ontwerp, versimpelingen, actie/observatie-encoding.
Andere documenten verwijzen hiernaar, kopiëren niet.

---

## 1. Kernidee: N werelden zijn een dimensie, geen processen

De standaardaanpak in RL is `SubprocVecEnv`: N losse processen die elk hun
eigen environment stappen. Dat kost inter-process communicatie per stap en
je bent per stap zo traag als je traagste worker. Op een hybride CPU met
P- en E-cores is dat structureel verlies.

Hier staat N vooraan op elke array. `ent`, `dirn`, `item`, `buf_in`,
`buf_out`, `timer`, `ore` hebben allemaal vorm `(N, H, W)`. Elke
sim-operatie is één numpy-call over alle werelden tegelijk. Eén tick voor
4096 werelden = evenveel numpy-calls als één tick voor 1 wereld, alleen op
grotere arrays.

Gevolg voor de code: **een Python-loop over de N-dimensie is een bug.**
Loops over de grid-diagonaal binnen een fixed-point zijn wél OK — die zijn
begrensd door `H + W` en werken nog steeds op alle N tegelijk.

---

## 2. Entiteiten en items

```
EMPTY DRILL BELT INSERTER FURNACE ASSEMBLER CHEST      (N_ENT = 7)
NO_ITEM ORE PLATE GEAR COAL                            (N_ITEM = 5)
richtingen: 0=noord 1=oost 2=zuid 3=west
```

Per cel houden we bij: entiteitstype, richting, het item dát op de cel ligt
(alleen zinvol voor belts), input-buffer, output-buffer, en een timer.
Chests zijn géén cel-inventory maar een globale teller per env:
`chest[(N, N_ITEM)]` telt totaal afgeleverd.

### Groottes — een entiteit beslaat meer dan één cel

Sinds 2026-08-07 (DEC-17). Daarvóór was alles 1×1, en dat week zichtbaar af
van het spel: een mining drill beslaat er negen.

| Entiteit | Grootte |
|---|---|
| Electric mining drill | **3×3** |
| Assembling machine 1 | **3×3** |
| Stone furnace | **2×2** |
| Belt, inserter, chest | 1×1 |

**Het anker houdt dat bij elkaar.** Eén array erbij: `anker (N,H,W) int32` —
per cel de platte index van de linkerbovenhoek van de entiteit die er staat,
of −1 als de cel leeg is. Daaruit volgt de rest:

- `ent` en `dirn` staan op **alle** tegels van de footprint, zodat
  bezettingscontrole en observatie geen uitzonderingen kennen
- `timer`, `buf_in` en `buf_out` staan **alleen op de ankercel** — anders zou
  een 3×3-drill negen keer produceren
- machinelogica draait op het masker `anker == eigen index`, dus nog steeds
  volledig vectorieel: geen loop over N, geen loop over footprints
- een inserter die tegen een footprint-tegel staat, verwijst via `anker` door
  naar de buffers. Gevolg: een 2×2-furnace is vanaf **elke zijde** te
  bedienen, net als in het spel

**Eén conventie: het anker is de linkerbovenhoek.** Een middenpunt bestaat
niet voor een 2×2, en twee conventies naast elkaar is een bug die op je wacht.

### De uitvoertegel

Een drill duwt niet meer "op de cel voor zich" maar op het **midden van één
zijde**, en zijn richting bepaalt welke zijde. Bij anker `(y,x)` en grootte
`(h,w)`:

```
noord -> (y-1,     x+w//2)      zuid -> (y+h,     x+w//2)
oost  -> (y+h//2,  x+w  )       west -> (y+h//2,  x-1   )
```

Voor 1×1 valt dat terug op precies het oude gedrag — dat was het criterium,
niet toeval: met alle groottes op 1×1 hoort de simulator zich bit-identiek te
gedragen aan de versie ervoor. Die test staat in `tests/test_sim.py` en is de
enige manier om "de wereld is veranderd" te scheiden van "de implementatie is
stuk". Wijst de uitvoertegel buiten het bord, dan levert de drill niets.

De agent **ziet** die tegel: dat is een eigen observatiekanaal. Zonder dat zou
hij anker + richting + grootte + de zijde-middenformule zelf moeten afleiden,
en dat is niet de vaardigheid die we willen meten.

### `front` / `back`

`_refresh_targets()` berekent per cel de platte index van de cel vóór en
achter zich, gegeven de richting, plus twee maskers of die binnen het grid
vallen. Dat is de hele buurman-logica: belts duwen naar `front`, inserters
pakken van `back` en zetten neer op `front`. Wordt herberekend na elke
succesvolle `place()`.

---

## 3. De tick-volgorde

```python
_step_machines()    # timers, productie, drill duwt zelf op de belt
_step_inserters()   # pakken van back, zetten op front
if tick % belt_period == 0:
    _step_belts()   # items schuiven één tegel op
```

De belt beweegt dus niet elke tick maar elke `belt_period` ticks (default
8). Dat is de discretisatie van beltsnelheid.

### Belt-stap is een fixed-point

Een item schuift op als de tegel ervoor vrijkomt — en die komt vrij als
zijn eigen voorganger opschuift. Dat is een keten, geen lokale beslissing.
De oplossing: begin met "alles wat naar een lege tegel kijkt mag", en
propageer dat `H + W` keer terug door de keten tot het stabiel is.

Daarna nog een conflictronde: als twee belts naar dezelfde cel duwen mag er
maar één winnen. Dat gebeurt met `np.minimum.at` op de bron-index —
deterministisch (laagste index wint), niet random.

### Machines

- **Drill**: timer loopt, bij 0 komt er 1 erts in `buf_out`, en de drill
  duwt zelf op de belt ervoor (zoals in het echte spel).
- **Furnace / Assembler**: consumeren `need` items uit `buf_in`, starten een
  timer, en leveren bij 0 één output in `buf_out`. Recepten staan in
  `Config` als `(input_item, input_count, output_item)`.
- Buffers zijn begrensd door `machine_in_cap` / `machine_out_cap`; een volle
  outputbuffer stopt de productie. Dat is wat een backpressure oplevert.

### Inserters

Kijken naar `back` (bron) en `front` (doel). Bron mag een belt met item zijn
of een machine met `buf_out > 0`. Doel mag een lege belt, een chest, of een
machine waarvan het recept dit item als input accepteert en waarvan de
inputbuffer niet vol is. Na een succesvolle swing staat de timer op
`inserter_ticks`.

---

## 4. Environment-laag (`env.py`)

### Observatie

`(N, C, H, W)` float32, met C = `N_ENT + 4 + 1 + (N_ITEM-1) + 2 + 1 + 1` = **20**:

| kanalen | wat |
|---|---|
| 7 | one-hot entiteitstype |
| 4 | richting — alleen voor drill, belt en inserter |
| 1 | erts onder de cel |
| **4** | item op de belt-tegel (ore / plate / gear / **coal**) |
| 2 | `buf_in` en `buf_out`, genormaliseerd op de cap |
| 1 | beurtnummer `t / build_steps`, over het hele vlak |
| 1 | uitvoertegel van een machine (zie hierboven) |

Was 19 tot 2026-08-08; coal maakte er 20 van. Een ouder checkpoint blijft
bruikbaar via `migrate.py`, dat het nieuwe kanaal op gewicht nul zet — dan
gedraagt het netwerk zich identiek en leert het de rest erbij.

Dit is al de juiste vorm voor een CNN — geen reshape nodig in de policy.

### Actie

Formaat **v2** sinds 2026-08-06. De vorige versie staat beschreven in
[`train/migrate.py`](../factosim/train/migrate.py), samen met de omzetting
van oude checkpoints.

```
a = 0                                 -> niets doen
a = 1                                 -> klaar met bouwen
a = 2 + (cell * 3 + t) * 4 + d        -> drill / belt / inserter
a = 2 + HW*12 + cell * 3 + t          -> furnace / assembler / chest
```

Voor 12×12 zijn dat 2162 acties, tegen 3457 in v1. Furnace, assembler en
chest krijgen geen richting meer aangeboden: die doet mechanisch niets, niet
bij ons en niet in het spel, en 1296 van de 3456 bouwacties waren daardoor
duplicaten. Zie [`SPELREGELS.md`](SPELREGELS.md) N14 en N16.

Gebruik `env.encode()` / `env.decode()`, nooit de formule met de hand — dat
is precies waar een off-by-one een agent stil laat falen.

Nog steeds groot voor één softmax. De bekende volgende stap blijft een
**gefactoriseerde head**: aparte outputs voor cel, type en richting.
Zie [`ROADMAP.md`](ROADMAP.md) fase 2.

#### Het palette (masker)

Sinds 2026-08-07 deelt elke task alleen de entiteitstypes uit die hij zelf
weglaat: `env.action_mask()` geeft `(n_actions,)` bool, en alles daarbuiten
gaat op `finfo.min` vóór het sampelen — in `ppo.py`, in `evaluate()` en in
`random_actions()`.

Bewust een **masker en geen kleinere actieruimte**: de netwerkvorm blijft dan
gelijk over de hele ladder, dus warm start blijft één `load_state_dict`. Het
palette volgt uit de task (`tasks._task`), niet uit een aparte instelling.
Waarom het er is: [`CURRICULUM.md`](CURRICULUM.md) §Het palette en F17.1/F18 in
[`FINDINGS.md`](FINDINGS.md).

### Reward

- +1 per geproduceerd doel-item in de chest sinds de vorige stap
- +`first_item_bonus` (default 5) de eerste keer dat een env überhaupt
  scoort — dit is het signaal dat "je hebt een werkende keten" beloont, los
  van hoeveel hij produceert
- −`illegal_penalty` (default 0,05) voor een geweigerde plaatsing
- +`klaar_bonus` (**default 0 = uit**) aan het eind van de episode, voor wie
  `klaar` heeft gezegd:
  `klaar_bonus × (build_steps − beurt) / (build_steps − min_zetten − 1)`,
  geclipt op [0, 1] en **alleen als er geproduceerd is**. Genormaliseerd op
  wat de task minimaal vraagt (DEC-24), zodat optimaal stoppen altijd de
  volle bonus geeft — of dat nu in beurt 2 is (één zet) of beurt 3 (twee)

Die laatste bestaat omdat `klaar` anders een **gedomineerde actie** is: nul
opbrengst, net als een nutteloze plaatsing, maar hij sluit alle latere zetten
uit. Gemeten koos geen enkele policy hem ooit (F24). De voorwaarde "er is
geproduceerd" is geen detail maar wat het ongevaarlijk maakt — zonder die
voorwaarde is meteen stoppen op een task met een lage vloer lucratiever dan
proberen, en dan sterft de exploratie. Staat default uit omdat alle metingen
tot en met F24 zonder zijn gedaan; aanzetten is een experiment met baseline,
geen instelling.

Een episode is `build_steps` bouwstappen van elk `ticks_per_step` ticks,
gevolgd door `settle_ticks` ticks laten lopen zodat een keten die pas op het
eind af komt nog kan produceren.

### Brandstof en bron-kisten

Sinds 2026-08-08 (DEC-23) is de **stone furnace een burner**: zonder coal
staat hij stil, hoeveel erts er ook in zit. Twee arrays erbij:

| Array | Wat |
|---|---|
| `fuel (N,H,W) int32` | brandstof in **ticks**, op het anker van de machine. Een coal is 667 ticks — 4 MJ bij 90 kW, gedeeld door onze 4× snellere tick |
| `chest_bron (N,H,W) int8` | welk item deze kist **levert**. Een kist met een bron raakt niet leeg; een gewone kist blijft een eindpunt |

Een inserter die coal in een furnace stopt vult `fuel` in plaats van `buf_in`;
coal is brandstof, geen grondstof.

**Bewuste versimpeling:** de hele smeltcyclus wordt vooraf van de brandstof
afgeschreven (`fuel -= furnace_ticks` bij de start) in plaats van tick voor
tick. Het verbruik per plaat is identiek — 13 platen per coal, zoals in het
spel — en het scheelt een teller die elke tick over alle N werelden moet lopen.

**Waarom een bron-kist en niet een tweede mijnketen:** brandstof is in het
curriculum een *gegeven*, geen puzzel. Een task die ook de coal-toevoer moet
bouwen kost een derde inserter, en dan valt de vloer van de klif die F13
beschrijft. De bron-kist houdt de taak meetbaar.

### Placement-regels

Een plaatsing is legaal als **de hele footprint** binnen het bord valt en leeg
is. Voor een drill geldt daarbovenop: minstens één **hoektegel** van de 3×3
ligt op erts. Alle andere entiteiten mogen overal, ook op erts. Er is geen
kosten- of inventarismodel: bouwen is gratis.

Het spel is hier ruimer — daar volstaat erts ergens in het 5×5-mijngebied van
de drill. Dat nemen we bewust niet over: strenger dan het spel is de veilige
kant (DEC-14), en het scheelt exploratieruimte.

Twee gevolgen die je bij het lezen van `illegal_rate` moet weten:

- een 3×3 kan niet verankeren op de laatste twee rijen of kolommen — van de
  144 cellen blijven er 100 over voor een 3×3 en 121 voor een 2×2
- op een 2×2-ertsveld heeft een 3×3-drill **12** legale ankerposities

Een deel van de actieruimte is daarmee permanent illegaal. Dat is geen bug;
het is de prijs van "één actie plaatst de hele entiteit", zoals in het spel.

---

## 4b. Formaatgeschiedenis

Verandert de actieruimte of het aantal observatiekanalen, dan past een ouder
checkpoint niet meer op het netwerk. Wat er wanneer veranderde:

| Versie | Acties (12×12) | Obs-kanalen | Wat er gebeurde |
|---|---|---|---|
| v1 | 3457 | 17 | eerste opzet |
| v2 (2026-08-06) | **2162** | **18** | richting weg bij furnace/assembler/chest (die deed mechanisch niets, 1296 duplicaten), klaar-actie erbij, beurtnummer-kanaal erbij |
| v3 (2026-08-07) | 2162 | **19** | multi-tile entiteiten; uitvoertegel-kanaal erbij |

v1 → v2 heeft een omzetting in [`train/migrate.py`](../factosim/train/migrate.py);
v2 → v3 laat het nieuwe kanaal op nul beginnen. Het **palette** (§Actie)
verandert de vorm níét — dat is precies waarom het een masker is.

---

## 5. Curriculum (`tasks.py`)

Elke task bouwt een deel voor en laat de agent de rest afmaken, en voegt
precies één ding toe ten opzichte van de vorige.

**Welke tasks er zijn en wat ze vragen staat in
[`CURRICULUM.md`](CURRICULUM.md)** — hier niet, want dan staat het op twee
plekken en loopt het uiteen. Dit hoofdstuk gaat alleen over het mechanisme:

- `Task` is een `FactoEnv` met een `prebuild`-functie die na elke `reset()`
  draait. Een task is dus niet meer dan "welke cellen staan er al".
- Die prebuild mag per wereld verschillen en per episode opnieuw trekken —
  dat is hoe variatie erin komt (`b002` trekt een willekeurige ontbrekende
  belttegel). Let op: dan is `reset()` **niet idempotent**, en code die
  twee keer reset om iets te tonen kijkt naar een andere wereld.
- De reden dat dit een ladder móét zijn en niet een keuze is, staat in
  [`FINDINGS.md`](FINDINGS.md): zonder gradient leert PPO per definitie
  niets.

---

## 6. Bewuste versimpelingen

Elke regel hieronder is een keuze, geen omissie. Voeg detail pas toe als
validatie tegen het echte spel laat zien dat het je resultaat verandert.

Deze tabel is de bron. [`SPELREGELS.md`](SPELREGELS.md) §9 zet dezelfde
versimpelingen om in een nakijklijst voor iemand die het spel kent — daar
staat de vraag "leert dit de agent iets verkeerds", hier staat wat er is
versimpeld.

| Versimpeling | Echt spel | Wanneer relevant |
|---|---|---|
| Belt houdt 1 item per tegel | 8 items, twee lanes | zodra absolute doorvoer moet kloppen |
| ~~Volle belt-lus beweegt niet~~ | ~~beweegt wel~~ | **geschrapt 2026-08-06** — een volgepakte belt staat in het spel óók stil. Geen versimpeling maar correct gedrag. Zie [`SPELREGELS.md`](SPELREGELS.md) N12 |
| Chest is een globale teller, geen inventory | echte inventory, uithaalbaar | zodra items uit chests terug moeten |
| Machines zijn 1×1 | assembler is 3×3, furnace 2×2 | bij blueprint-export naar het echte spel |
| Inserter pakt recht van achter naar voor | idem, maar met hand-capaciteit en swing-fase | bij realistische doorvoer |
| Bouwen is gratis, geen inventaris | kost items en tijd | pas bij een agent die het echte spel speelt |
| Geen stroom, vervuiling, biters, fluids | wel | fase 5 |

---

## 7. Waar dit heen gaat

De numpy-implementatie is de **referentie-implementatie**: leesbaar,
testbaar, en het ijkpunt waartegen elke snellere versie gevalideerd wordt.
Een herschrijving in Rust (pyo3 + rayon) of numba is pas het werk waard als
de logica vaststaat — niet eerder. Zie [`ROADMAP.md`](ROADMAP.md) fase 4.

---

*Last Updated: 2026-08-05*
