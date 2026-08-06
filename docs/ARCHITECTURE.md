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
NO_ITEM ORE PLATE GEAR                                 (N_ITEM = 4)
richtingen: 0=noord 1=oost 2=zuid 3=west
```

Per cel houden we bij: entiteitstype, richting, het item dát op de cel ligt
(alleen zinvol voor belts), input-buffer, output-buffer, en een timer.
Chests zijn géén cel-inventory maar een globale teller per env:
`chest[(N, N_ITEM)]` telt totaal afgeleverd.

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

`(N, C, H, W)` float32, met C = `N_ENT + 4 + 1 + (N_ITEM-1) + 2 + 1` = 18:

| kanalen | wat |
|---|---|
| 7 | one-hot entiteitstype |
| 4 | richting — alleen voor drill, belt en inserter |
| 1 | erts onder de cel |
| 3 | item op de belt-tegel (ore / plate / gear) |
| 2 | `buf_in` en `buf_out`, genormaliseerd op de cap |
| 1 | beurtnummer `t / build_steps`, over het hele vlak |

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

### Reward

- +1 per geproduceerd doel-item in de chest sinds de vorige stap
- +`first_item_bonus` (default 5) de eerste keer dat een env überhaupt
  scoort — dit is het signaal dat "je hebt een werkende keten" beloont, los
  van hoeveel hij produceert
- −`illegal_penalty` (default 0,05) voor een geweigerde plaatsing

Een episode is `build_steps` bouwstappen van elk `ticks_per_step` ticks,
gevolgd door `settle_ticks` ticks laten lopen zodat een keten die pas op het
eind af komt nog kan produceren.

### Placement-regels

Een plaatsing is legaal als de cel leeg is, en — voor drills — als er erts
onder ligt. Alle andere entiteiten mogen overal, ook op erts. Er is geen
kosten- of inventarismodel: bouwen is gratis.

---

## 5. Curriculum (`tasks.py`)

Elke trede bouwt een deel voor en laat de agent de rest afmaken, en voegt
precies één ding toe ten opzichte van de vorige.

**Welke tredes er zijn en wat ze vragen staat in
[`CURRICULUM.md`](CURRICULUM.md)** — hier niet, want dan staat het op twee
plekken en loopt het uiteen. Dit hoofdstuk gaat alleen over het mechanisme:

- `Task` is een `FactoEnv` met een `prebuild`-functie die na elke `reset()`
  draait. Een trede is dus niet meer dan "welke cellen staan er al".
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
