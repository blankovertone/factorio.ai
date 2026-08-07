# Spelregels van factosim — nakijklijst

**Waarvoor dit document is:** de simulator speelt een sterk versimpelde
versie van Factorio. Elke versimpeling is een keuze, maar een keuze die
verkeerd uitpakt leert de agent iets aan wat in het echte spel niet klopt —
en dat merk je pas in fase 3, als een blueprint niet werkt.

Hieronder staat **elke regel zoals de code hem nu daadwerkelijk speelt**,
genummerd. Naast elke regel staat wat het echte spel doet, voor zover dat
afwijkt. Reageer per nummer: *"R7 klopt niet, want …"*.

- **De code is de bron**, niet dit document. Bij twijfel wint `factosim/sim.py`.
- Getallen die uit het echte spel moeten komen staan als `?` — die zijn nog
  niet geijkt (fase 4, zie [`FACTORIO-DATA.md`](FACTORIO-DATA.md)).
- Het technische hoe staat in [`ARCHITECTURE.md`](ARCHITECTURE.md).
- Zelf kijken: `python scripts/trace_episode.py` schrijft een schaakbord in
  de terminal en een HTML-pagina met een schuifbalk over de bouwstappen.

**Status per regel:** ✅ nagekeken en akkoord · 🔧 aanpassing gevraagd, zie
§10 · leeg = nog niet nagekeken.

---

## 1. Het bord

| | | Nagekeken |
|---|---|---|
| **R1** | Het bord is een raster van 12×12 tegels. Rij 0 is bovenaan, kolom 0 links. Een cel schrijven we als `(rij,kolom)`. | ✅ |
| **R2** | Er is één ertsveld: rijen 7–8, kolommen 1–2 — vier tegels. Dat is de enige plek waar een drill mag staan. | 🔧 zie N1 |
| **R3** | **Erts raakt nooit op.** Een tegel met erts levert oneindig. In het echte spel heeft elke tegel een eindige hoeveelheid. | ✅ akkoord voor deze fase |
| **R4** | Buiten het bord bestaat niets. Een belt die naar de rand wijst, duwt nergens heen. | ✅ |
| **R5** | Er is geen speler op het bord. Bouwen gebeurt van bovenaf, zonder loopafstand of bereik. | ✅ dit is de **editor/sandbox-modus** van Factorio, niet survival |

## 2. De onderdelen

Er zijn zes dingen die je kunt neerzetten.

> **R0 — geldt voor alles.** Elke entiteit is **1×1 tegel**. In het echte spel
> is een electric mining drill 3×3, een stone furnace 2×2 en een assembler
> 3×3. Dit is de grootste afwijking in dit document; alle regels hieronder
> gaan er stilzwijgend van uit. Bevestigd in N7 — let op dat die groottes
> onderling verschillen, wat bij Q10 een uitlijnprobleem geeft.

*R11 (belt-dichtheid), R20 (inserter) en R23 (furnace) zijn tijdens de
physics-discussie al doorgemeten — zie N5 en N6 — maar wachten nog op je
regel-voor-regel oordeel.*

### Drill

| | | Nagekeken |
|---|---|---|
| **R6** | Mag alleen op een tegel met erts. Elders is de plaatsing ongeldig. | ✅ bewust strenger dan het spel — N4 |
| **R7** | Levert 1 erts per 30 ticks in zijn eigen uitvoerbuffer (max 8). Zit die vol, dan stopt hij. | ✅ absoluut 4× te snel, maar in verhouding tot de belt exact goed — N3, N5 |
| **R8** | Duwt zelf erts op de belt-tegel waar hij naar kijkt, als die vrij is. Precies één tegel, bepaald door zijn richting. | 🔧 principe klopt; de echte outputtegel is het **midden van één zijde** van de 3×3 — N10 |
| **R9** | Een inserter mag ook uit een drill pakken. | ❌ **fout** — een drill duwt alleen op zijn eigen outputtegel. N9 |
| **R10** | Geen brandstof, geen stroom, geen vervuiling. | ✅ akkoord voor deze fase; echt is het stroom of brandstof |

### Belt

| | | Nagekeken |
|---|---|---|
| **R11** | Draagt **maximaal 1 item per tegel**. Echt: 4 per tegel per lane, 8 over twee lanes. | ✅ we rekenen bewust met **één lane** — N5 |
| **R12** | Schuift items 1 tegel op per 8 ticks, in de richting waar de belt naar wijst. | ✅ verhouding tot de drill klopt exact — N5 |
| **R13** | Alle belts op het bord schuiven op **hetzelfde moment**, wereldbreed in de pas. Er is geen aparte fase per belt. | ✅ echt beweegt continu met subposities, ons effect is gelijk |
| **R14** | Een item schuift alleen op als de tegel ervoor vrij is én ook een belt is. Zit er iets voor, dan blijft het staan (backpressure). | ✅ |
| **R15** | Duwen twee belts naar dezelfde tegel, dan wint altijd dezelfde — de laagste celindex, dus links/boven. | 🔧 echt heeft de **doorlopende** belt voorrang — N11 |
| **R16** | Een belt die naar een niet-belt wijst, geeft niets af. Een belt levert niet zelf in een chest of machine; daar is altijd een inserter voor nodig. | ✅ het item wacht op een inserter |
| **R17** | Er zijn geen splitters, geen underground belts, geen sideloading, en geen belt-tiers. | ✅ bestaan wel, bewust nog niet — eerst de basis |
| **R18** | Een volledig gevulde belt staat stil. | ✅ **klopt ook in het spel** — dit was geen versimpeling. N12 |

### Inserter

| | | Nagekeken |
|---|---|---|
| **R19** | Pakt van de tegel **achter** zich en zet neer op de tegel **vóór** zich. Beide bepaald door zijn richting. | ✅ |
| **R20** | Verplaatst 1 item per 12 ticks. Geen hand-capaciteit, geen stack bonus, geen zwaaifase, geen filter, geen stroom. | 🔧 moet 18 ticks zijn — N6 |
| **R21** | Pakt van: een belt met een item erop, of een machine met iets in de uitvoerbuffer. **Nooit uit een chest.** | ❌ **twee fouten** — N13 |
| **R22** | Zet neer op: een lege belt-tegel, een chest, of een machine — maar alleen als het recept van die machine dat item als invoer vraagt en de invoerbuffer niet vol is. Anders doet hij niets. | ✅ hij "weet" wat de machine vraagt, en pakt het anders niet op |

### Furnace

| | | Nagekeken |
|---|---|---|
| **R23** | Recept: 1 erts → 1 plaat, per 32 ticks. Eén recept, niet instelbaar. | 🔧 moet 48 ticks zijn — N5. Furnace hoort niet in de eerste tests |
| **R24** | Invoerbuffer 8, uitvoerbuffer 8. Volle uitvoer = productie stopt. | ✅ voor de tests; in-game groter, later aanpassen |
| **R25** | **Geen brandstof en geen stroom nodig.** | ✅ voor de tests; echt is het brandstof (90 kW burner) |
| **R26** | Zijn richting doet mechanisch niets — zie §7. | ✅ **klopt ook in het spel** — dat maakt V7 een actieruimte-fix, geen sim-fix. N14 |

### Assembler

| | | Nagekeken |
|---|---|---|
| **R27** | Recept: 2 platen → 1 tandwiel, per 30 ticks. Eén recept, niet instelbaar. | 🔧 moet 15 ticks zijn — N8. Wordt door geen enkele taak gebruikt |
| **R28** | Verder identiek aan de furnace: buffers 8/8, geen stroom, richting doet niets. | ✅ voor de tests; in-game andere buffers |

### Chest

| | | Nagekeken |
|---|---|---|
| **R29** | Is **geen kist maar een teller**. Wat erin gaat, telt op bij de score van die wereld en verdwijnt van het bord. | ✅ voor de tests; in-game een ander doel |
| **R30** | Er kan niets uit. Een keten via een chest bouwen kan dus niet. | ✅ voor de tests; in-game wel. Hangt samen met R21 — N13 |
| **R31** | Onbeperkt, en zonder richting. | ✅ voor de tests; in-game een slotlimiet |

## 3. De klok

60 ticks = 1 seconde speeltijd. Binnen één tick gebeurt dit, in deze volgorde:

1. **machines** — timers lopen, productie komt vrij, de drill duwt op de belt
2. **inserters** — pakken en neerzetten
3. **belts** — maar alleen elke 8e tick

| Onderdeel | factosim | Factorio 1.1 | Zou moeten zijn |
|---|---|---|---|
| Belt, 1 tegel | 8 ticks | 32 ticks (1,875 tegels/s) | **8** ✅ |
| Drill, 1 erts | 30 ticks | 120 ticks (0,5/s) | **30** ✅ |
| Furnace, 1 plaat | 32 ticks | 192 ticks (0,3125/s) | **48** 🔧 |
| Inserter, 1 item | 12 ticks | 71,5 ticks (302°/s) | **18** 🔧 |
| Assembler, 1 tandwiel | 30 ticks | 60 ticks (0,5 s ÷ speed 0,5) | **15** 🔧 |
| Machinebuffers | 8 in, 8 uit | `?` | `?` |

**R32** — De getallen waren verzonnen; na de nakijkronde is de hele keten
geijkt (N3, N5, N6, N8). **factosim draait 4× sneller dan Factorio, uniform**
— dat is een tickrate, geen fout. De kolom "zou moeten zijn" is de waarde bij
díe klok. Drill en belt kloppen al; furnace en inserter zijn 1,5× te snel, de
assembler 2× te traag. Bronnen en afleiding:
[`FACTORIO-DATA.md`](FACTORIO-DATA.md).

## 4. Bouwen

| | | Nagekeken |
|---|---|---|
| **R33** | Eén actie plaatst één entiteit op één cel met één richting. | 🔧 nuance: één actie plaatst de **hele footprint**, hoe groot ook. Een 3×3 kost evenveel als een 1×1 — N15 |
| **R34** | Een plaatsing is geldig als de cel **leeg** is. Op een bezette cel bouwen mislukt — je kunt niets overbouwen of vervangen. | 🔧 bij multi-tile moet de **volledige** oppervlakte vrij zijn — N15 |
| **R35** | Extra regel voor de drill: er moet erts onder liggen (R6). | ✅ |
| **R36** | **Bouwen is gratis en direct.** Geen kosten, geen inventaris, geen bouwtijd, geen robots. | ✅ bewust; echt kost het erts/platen/tandwielen — N17 |
| **R37** | Er is geen sloop-actie. Wat staat, blijft staan tot het einde van de episode. | ✅ voor de tests; in-game kun je wel verwijderen — N17 |
| **R38** | Een mislukte plaatsing verandert niets aan het bord en kost alleen de beurt en een kleine straf. | ✅ |

## 5. Hoe de agent speelt

| | | Nagekeken |
|---|---|---|
| **R39** | Een episode is een vast aantal **bouwbeurten** — 6 bij t1, 24 bij t4. | ✅ |
| **R40** | Elke beurt kiest de agent één actie uit 3457: niets doen, of 12×12 cellen × 6 types × 4 richtingen. Daarna draait de simulator 40 ticks. | 🔧 er is géén "ik ben klaar"-actie — N16 |
| **R41** | Na de laatste beurt draait de simulator nog 600 ticks door, zodat een keten die pas op het eind af komt nog kan produceren. | ✅ |
| **R42** | De agent ziet het hele bord tegelijk als 17 lagen van 12×12: welk type waar staat, welke richting, waar erts ligt, welk item op welke belt-tegel, en hoe vol de machinebuffers zijn. | ✅ |
| **R43** | De agent ziet **geen** klok, geen beurtnummer, en niet wat hij eerder deed. | 🔧 wat hij bouwde ziet hij wél (het staat er); wat ontbreekt is het **beurtnummer** — N16 |

## 6. Punten

| | | Nagekeken |
|---|---|---|
| **R44** | **+1** voor elk doel-item dat sinds de vorige beurt in de kist is beland. | ✅ |
| **R45** | **+5** eenmalig, de eerste keer dat een wereld überhaupt iets aflevert. Dit beloont "je hebt een werkende keten", los van hoeveel hij produceert. | ✅ |
| **R46** | **−0,05** voor een geweigerde plaatsing. | ⚠️ verwaarloosbaar (0,2 % van de beloning), maar **nog niet verhogen** — N16 |
| **R47** | Verder niets: geen straf voor tijd, ruimte, omwegen of lelijke layouts. | ✅ |

## 7. Wat mij opviel bij het lezen van de code

Geen fouten, wel twee dingen die het leren beïnvloeden en die je moet weten:

**A. De richting van een furnace, assembler en chest doet niets.**
De simulator berekent voor elke cel een "voor" en "achter", maar leest die
alleen bij belts (R12), drills (R8) en inserters (R19). Een furnace naar het
noorden en dezelfde furnace naar het zuiden zijn identieke werelden.

Gevolg: van de 3456 bouwacties zijn er **1296 exacte duplicaten** — vier
richtingen voor drie types die er niets mee doen. De agent moet dus leren dat
een derde van zijn keuzemenu er niet toe doet. Dat is niet kapot, maar het
maakt het probleem groter dan nodig. Voor een chest is de richting niet eens
zichtbaar in de observatie; voor furnace en assembler wél — die ziet dus een
verschil dat geen enkel gevolg heeft.

**B. Erts is oneindig (R3) en bouwen is gratis (R36).**
Samen betekent dat: méér bouwen is nooit duur. In het echte spel is precies dat
de kern van het ontwerpprobleem. Dit verklaart waarschijnlijk F5.2 — de policy
zette een tweede drill bij omdat dat niets kostte.

## 8. Wat er helemaal niet in zit

Stroom · brandstof · vervuiling · biters · fluids en pijpen · onderzoek ·
bouwkosten en inventaris · de speler · trein en robots · splitters en
underground belts · meerdere recepten per machine · machine-tiers ·
modules · circuitnetwerk · dag-nachtcyclus.

## 9. Nakijklijst — waar het mis kan gaan

De volledige lijst versimpelingen staat in
[`ARCHITECTURE.md`](ARCHITECTURE.md) §6 — dat blijft de bron. Hieronder
dezelfde keuzes, maar gerangschikt naar één vraag: **leert dit de agent iets
wat in het echte spel niet klopt?** Zeg per punt of je het ermee eens bent.

| # | Afwijking | Wat de agent hierdoor verkeerd kan leren | Wanneer het bijt |
|---|---|---|---|
| **V1** | Alles is 1×1 (R0) | Layouts die in het echte spel overlappen en dus illegaal zijn. F5.2 is hier al een voorbeeld van: de tweede drill staat pal naast de eerste | fase 3 — dit is Q10 |
| **V2** | Bouwen is gratis, erts is oneindig (R3, R36) | "Meer bouwen kan geen kwaad". Dit ís geldig Factorio — het is de editor/sandbox-modus (R5) — maar wat je daar leert geldt niet in survival | zodra efficiëntie meetelt |
| **V3** | Belt draagt 1 item per tegel (R11) | Verkeerde verhoudingen: hoeveel drills één belt aankan, hoeveel furnaces één belt voedt | zodra doorvoer moet kloppen |
| **V4** | Timings zijn verzonnen (R32) | Verkeerde ratio's tussen machines | fase 4 |
| **V5** | Geen stroom of brandstof (R10, R25) | Layouts zonder ruimte voor palen of brandstoftoevoer | fase 4/5 |
| **V6** | Chest is een teller, niets komt eruit (R29, R30) | Geen begrip van buffering of van een keten via opslag | fase 4 |
| **V7** | Richting van furnace/assembler/chest is betekenisloos (§7A) | Verspilde capaciteit in de actieruimte; leert een onderscheid dat niet bestaat | nu al, kost leertijd |
| **V8** | Geen splitters, geen underground (R17) | Kan geen enkele echte bus-layout bouwen | fase 4 |
| **V9** | Samenvloeien: laagste index wint altijd (R15) | Rekent op een voorrang die in het spel niet zo werkt | zodra er lijnen samenkomen |
| **V10** | Niets kan gesloopt of vervangen worden (R34, R37) | Geen herstel van een fout — één misplaatsing blokkeert een cel permanent | vanaf t2, waar meer gebouwd moet worden |

> **Volgorde herzien na de nakijkronde:** de nummers blijven staan (er wordt
> naar verwezen), maar de rangschikking klopt niet meer. **V4 (timings) hoort
> hoger** — drill 4× en furnace 6× te snel, en de fix is twee constanten. V3
> (belt-dichtheid) blijft lager: de doorvoer per lane klopt al, alleen de
> buffering wijkt af. Zie N5.

---

## 10. Nakijkronde — bevindingen

Nagekeken door Koen (kent het spel). Genummerd als **N-xx**; wat een
beslissing wordt, verhuist naar `DEC-xx` in
[`.context/decisions.md`](../.context/decisions.md).

### Wat er op 2026-08-06 is doorgevoerd

| Wijziging | Waar | Uit |
|---|---|---|
| Inserter mag niet meer uit een drill pakken | `sim.py` | N9 |
| Bij samenvloeien gaat de doorlopende belt voor | `sim.py` | N11 |
| `furnace_ticks` 32 → 48 | `Config` | N5 |
| `inserter_ticks` 12 → 18 | `Config` | N6 |
| `assembler_ticks` 30 → 15 | `Config` | N8 |
| Richting weg uit de actie voor furnace/assembler/chest | `env.py` | N14 |
| "Klaar met bouwen" als actie | `env.py` | N16 |
| Beurtnummer als 18e observatiekanaal | `env.py` | N16 |
| Migratie van v1-checkpoints | `train/migrate.py` | — |

Gevolgen die daaruit volgden en al verwerkt zijn:

- Actieruimte 3457 → **2162**, observatie 17 → **18** kanalen
- `scripts/demo.py` levert **23** platen in plaats van 35 (F1 herijkt)
- `ScriptedAgent` zegt nu `KLAAR` in plaats van een no-op
- Testsuite van 50 naar **86** invarianten

**Nog niet gedaan:** het ertsveld naar 3×3 en de entiteitsgroottes (N1, N7,
N10, N15) — dat is Q10 en vraagt multi-tile entiteiten in `sim.py`. En de
`illegal_penalty` blijft op 0,05 tot de nieuwe `illegal_rate` gemeten is
(N16).

### N1 · 2026-08-06 · Ertsveld 2×2 → 3×3 (raakt R2, R0, V1)

**Voorstel:** het ertsveld naar rijen 6–8 × kolommen 1–3, omdat een mining
drill in het echte spel 3×3 is en dus niet op een 2×2-veld past.

**Gemeten** (`gratis-drillplekken` = ertstegel waar niets staat en waar een
1×1-drill direct op de bestaande t1-belt kan uitvoeren):

| Ertsveld | Ertstegels | Gratis-drillplekken | Random kans op score (t1) |
|---|---|---|---|
| 2×2 (nu) | 4 | 1 — (8,2) noord | 0,309 % |
| 3×3 | 9 | 4 — (6,2)z (6,3)z (8,2)n (8,3)n | 0,309 % |

De ene plek bij 2×2 is exact de zet die de policy in F5.2 vond.

**Eerste conclusie — ingetrokken.** Er stond hier dat een 3×3-veld samen met
een 3×3-drill de tweede drill uit F5.2 onmogelijk maakt, omdat er dan precies
één drill past. Dat gold alleen onder de aanname dat de héle footprint op
erts moet staan. Koen: in Factorio volstaat **één hoek op erts**, en het
mijngebied is bovendien 5×5 (bevestigd op de
[wiki](https://wiki.factorio.com/electric_mining_drill)).

**Herrekend** — maximaal aantal 3×3-drills dat naast elkaar past en het
ertsveld raakt:

| Ertsveld | Regel: hele 3×3 op erts | Regel: 1 hoek op erts (echt) |
|---|---|---|
| 2×2 (nu) | 0 plekken — geen drill past | 12 plekken, **2** drills |
| 3×3 | 1 plek, **1** drill | 20 plekken, **4** drills |

**Conclusie, herzien:**

1. **Het veld moet groter** — maar de reden is een andere dan gedacht. Op een
   2×2-veld kan een echte 3×3-drill niet netjes staan; het veld is degenereerd,
   niet krap. Koens voorstel klopt.
2. **Groottes lossen F5.2 niet op.** Ook met echte footprints passen er 2 tot
   4 drills rond het veld. De gratis tweede drill is dus geen
   *geometrieprobleem* maar een *kostenprobleem*: bouwen is gratis (V2). Wie
   F5.2 wil wegnemen, moet daar zijn, niet bij de afmetingen.
3. **Q10 blijft de moeite waard**, maar om de eerste reden: layouts die in de
   sim legaal zijn en in het spel overlappen. Niet om de uitbuiting.

**Gevolg voor Q10:** dit pleit nog steeds voor *de sim krijgt echte groottes*
(fase 4) boven *de export mapt 1×1* (fase 3), en voor doen vóór fase 2 —
transfer bakt een verkeerde les anders in een policy die we meeslepen.
Kosten: `sim.py` krijgt multi-tile entiteiten, en SC1 moet opnieuw (3 seeds).
De random baseline verandert niet (0,309 % in beide), dus F3 blijft geldig.

**Plaatsingsregel voor `place()` als Q10 doorgaat:** footprint 3×3, alle
negen tegels vrij, en **minstens één hoektegel op erts**.

### N2 · 2026-08-06 · We modelleren de editor-modus (raakt R5, R36, V2)

Bouwen zonder speler, zonder kosten en zonder inventaris is geen verzinsel:
dat is Factorio's editor/sandbox-modus. De versimpeling is dus geldig spel.
Wat er blijft staan is dat een layout die daar optimaal is, dat in survival
niet hoeft te zijn — V2 gaat over de *les*, niet over de *regel*.
### N3 · 2026-08-06 · De drill is ~4× te snel (raakt R7, R32)

Van de [wiki](https://wiki.factorio.com/electric_mining_drill): de electric
mining drill heeft mining speed **0,5/s**, footprint **3×3**, mijngebied
**5×5**, verbruik **90 kW**.

**Bevestigd door Koen: 2 seconden voor 1 erts** = 0,5 erts/s = 120 ticks.
Onze sim doet 1 erts per **30 ticks** = 2 erts/s — dus **4× te snel**. Geen
hypothese meer.

**Bron vastgelegd:** de wiki geeft per item de volledige specs. Dat is de
snelle route naast `--dump-data`; zie [`FACTORIO-DATA.md`](FACTORIO-DATA.md).

### N4 · 2026-08-06 · De plaatsingsregel is streng, en dat houden we zo (raakt R6)

Koen: een drill mag geplaatst worden zodra er erts in zijn **5×5-mijngebied**
ligt, niet in zijn 3×3-footprint. Een 3×3-drill op een enkele ertstegel is dus
legaal. Drie regels naast elkaar, op een 12×12 bord (`max` = drills die naast
elkaar passen zonder te overlappen):

| Ertsveld | streng: hele 3×3 op erts | 1 hoek van de 3×3 | echt: erts in de 5×5 |
|---|---|---|---|
| 1×1 | 0 plekken · 0 drills | 2 · 1 | 15 · 2 |
| 2×2 (nu) | 0 · 0 | 12 · 2 | 24 · 4 |
| 3×3 | 1 · 1 | 20 · 4 | 35 · 6 |

**Besluit: de sim houdt een regel die strenger is dan het spel** (drill alleen
op erts, R6). Bij Q10 wordt dat: **alle negen footprint-tegels vrij, en
minstens één hoektegel op erts** — de regel uit N1.

> **Vastgesteld 2026-08-07.** Hier stond eerst "alle negen tegels op erts",
> wat N1 tegensprak. Koen: de echte regel gaat over het 5×5-mijngebied, niet
> over de footprint; voor de training laten we die 5×5 vallen omdat strenger
> beter is, maar de hoekregel op de 3×3 is wat we aanhouden. Op een
> 3×3-ertsveld geeft "alles op erts" precies één legale positie en "een hoek"
> er ongeveer twintig — dat verschil bepaalt de moeilijkheid van elke trede
> met een drill erin. Reden: onze regel is
**strikter dan het echte spel**, en dat is de veilige kant op. Alles wat de
agent onder een strenge regel bouwt, is in het spel plaatsbaar — omgekeerd
niet. Een te ruime regel laat de agent layouts leren die niet bestaan, en dat
breekt pas bij de blueprint-export in fase 3.

**Wat het kost:** onvolledigheid, geen fout. De agent zal nooit de echte
truc ontdekken waarbij een drill half naast het ertsveld hangt en er met zijn
mijngebied in reikt. Dat kost pas iets zodra we *optimale* layouts willen —
fase 4/5. En de echte regel nu overnemen zou de gratis-drill-uitbuiting uit
F5.2 met een factor 6 vergroten (1 → 6 drills op een 3×3-veld).

### N5 · 2026-08-06 · Snelheid klopt, capaciteit niet — en de klok mag snel blijven

*Dit item is twee keer herzien tijdens de nakijkronde. Hieronder de eindstand;
de tussenversies stonden hier en zijn vervangen omdat ze de belt eerst tegen
twee lanes en daarna tegen de verkeerde tijdbasis afzetten.*

**De maat is één lane** (Koen: een drill voert uit op één kant van de belt, een
inserter ook). En de juiste vergelijking is niet "items per seconde" maar de
**verhouding tussen de onderdelen** — een uniforme tijdscompressie is
onschadelijk, dat is alleen een andere tickrate.

Alles genormaliseerd op één belt-tegel (ticks per handeling / ticks per tegel):

| Onderdeel | Echt (1.1) | factosim | Scheef |
|---|---|---|---|
| drill | 3,75 | 3,75 | **1,00×** |
| belt | 1,00 | 1,00 | 1,00× |
| furnace | 6,00 | 4,00 | **1,50×** |
| inserter | 2,24 | 1,50 | **1,49×** |

Die 3,75 is Koens punt in getal: tussen twee erts op de belt liggen 3,75
tegels — in het spel én bij ons, identiek. **factosim draait 4× sneller dan
Factorio, uniform voor drill en belt.** Dat is geen fout, dat is een keuze van
tickrate. `drill_ticks = 30` en `belt_period = 8` staan in perfecte verhouding.

**Wat wél scheef staat: furnace en inserter, allebei 1,5× te snel.** Bij de
huidige klok horen `furnace_ticks = 48` (nu 32) en `inserter_ticks = 18` (nu 12).

**Gemeten** (scripted agent, settle 600):

| Variant | scripted t1 | scripted t3 | random t1 `frac_nonzero` |
|---|---|---|---|
| nu (f=32, i=12) | 26 erts | 36 plaat | 0,309 % |
| **verhouding hersteld (f=48, i=18)** | **26 erts** | **24 plaat** | **0,309 %** |
| echte klok (alles 4× trager) | 5 erts | 5 plaat | 0,309 % |

De middelste rij is het advies: t1 verandert niet (die is drill-begrensd), t3
zakt van 36 naar 24 platen, en het leersignaal blijft exact gelijk. **Twee
constanten, geen verlies aan trainingssnelheid.** De onderste rij laat zien
waarom je de klok níét moet vertragen: dan blijft er van de absolute
productie vrijwel niets over.

**Los daarvan: de belt-capaciteit klopt niet.** Snelheid en capaciteit zijn
twee dingen. Eén drill legt 0,267 items per tegel neer, dus:

| | items/tegel | drills per lane |
|---|---|---|
| Echte lane | 4 | **15** |
| factosim | 1 | **3,75** |

Bij één drill is de belt voor 27 % bezet, dus in het huidige curriculum bijt
dit nergens. Het bijt zodra de agent opschaalt — meerdere drills op één lijn,
vanaf t4. Dat is V3, en het is geen constante die je kunt bijstellen: onze
belt heeft geen lanes en geen subposities per tegel.

### N6 · 2026-08-06 · De inserter, afgeleid uit de rotatiesnelheid (raakt R20)

De wiki geeft geen items/s, alleen **302°/s**. Koen: een inserter draait
altijd 180° tussen oppakken en afzetten, en haalt dus net geen twee rotaties
per seconde. Daaruit volgt:

- één zwaai van 180° = 180/302 = **0,596 s**
- een volledige cyclus (heen én terug) = 360° = **1,192 s** = 71,5 ticks
- doorvoer ≈ **0,84 items/s**

**Koens conclusie klopt:** een drill levert elke 2 s een erts, de inserter
heeft 1,19 s nodig — die is altijd op tijd, met 0,8 s marge. Ook bij ons: bij
de herstelde verhouding (18 ticks tegen 30) haalt de inserter het ruim.

De inserter is dus **nooit de beperking in een enkele lijn**, in geen van beide
versies. Waar hij dat wél is: een volle lane leeghalen. Echt heb je daar ~9
inserters voor nodig (7,5 items/s ÷ 0,84), bij ons ~2,25. Dat verschil van 4×
is opnieuw de belt-dichtheid uit N5, niet de inserter zelf. Het betekent wel
dat echte layouts inserter-banken nodig hebben die in onze sim overbodig zijn.

### N7 · 2026-08-06 · De furnace is 2×2, de assembler 3×3 (raakt R0)

Bevestigd, en zo stond het al in R0 en `ARCHITECTURE.md` §6. Vermeld hier
omdat het bij Q10 een complicatie is die 1×1 niet heeft: **de groottes lopen
niet gelijk**. Een 3×3-drill, een 2×2-furnace en een 3×3-assembler op één
raster betekent dat een keten niet op één rij past zoals nu, en dat
uitlijning zelf onderdeel van het probleem wordt. Dat is precies wat een
echte speler doet, en precies wat de agent nu niet leert.

### N8 · 2026-08-06 · De assembler is 2× te traag — en wordt nergens gebruikt (raakt R27)

Bronnen: [iron gear wheel](https://wiki.factorio.com/Iron_gear_wheel) (recept
2 platen → 1 tandwiel, 0,5 s) en
[assembling machine 1](https://wiki.factorio.com/Assembling_machine_1)
(crafting speed 0,5, 3×3, 75 kW). Werkelijke tijd = 0,5 / 0,5 = **1,0 s =
60 ticks**. Bij onze 4×-klok hoort dus **15 ticks**; we doen er 30.

Daarmee is de assembler de enige die de **andere kant op** afwijkt: 2× te
traag, waar furnace en inserter 1,5× te snel zijn.

**Maar het maakt vandaag niets uit:** geen enkele taak gebruikt de assembler.
t1, t2 en t4 mikken op erts, t3 op plaat; er is geen tandwiel-taak en
`ScriptedAgent` heeft er geen keten voor. Die 30 ticks hebben dus nooit een
meting beïnvloed. Het wordt relevant zodra er een t5 met tandwielen komt — en
dan meteen goed.

### N9 · 2026-08-06 · Een inserter mag NIET uit een drill pakken (raakt R9) — FOUT IN DE SIM

Koen: een drill duwt altijd op zijn eigen outputtegel, aan één kant. Een
inserter kan er niets uit halen. De wiki bevestigt dit niet expliciet (de
pagina beschrijft alleen het duwen), dus dit staat op Koens spelervaring —
goedkoop na te gaan in het spel zelf voordat we het doorvoeren.

**Wat onze sim vandaag doet** (`sim.py:243`): een inserter mag pakken uit
DRILL, FURNACE en ASSEMBLER zodra `buf_out > 0`. Gemeten gevolg:

| Keten | Tegels | Erts na 840 ticks |
|---|---|---|
| drill → inserter → chest | **3** | 27 |
| drill → belt → inserter → chest | 4 | 27 |

Er bestaat bij ons dus een **kortere keten dan in het spel**, met dezelfde
opbrengst. Dat raakt geen enkele huidige meting — t1 t/m t3 hebben de langere
keten voorgebouwd en `ScriptedAgent` gebruikt de korte niet — maar het raakt
**t4** direct: op een leeg grid is drie entiteiten plaatsen aanzienlijk
makkelijker dan vier, en die oplossing bestaat in Factorio niet.

**Fix:** `DRILL` uit de bronlijst van `_step_inserters` halen, zodat alleen
FURNACE en ASSEMBLER leverbaar zijn aan een inserter. Dat maakt de sim
strenger — dezelfde veilige richting als N4. Test erbij (verplicht bij een
wijziging in `sim.py`), en t4 opnieuw meten.

### N10 · 2026-08-06 · De outputtegel is het midden van één zijde (raakt R8)

Koen: bij een 3×3-drill zit de outputtegel altijd in het **midden van één
zijde**, en de rotatie bepaalt welke zijde. Rotatie is dus wel degelijk
betekenisvol voor een drill — anders dan voor furnace en assembler (§7A).

Op het wiki-icoon (`data/sprites/drill.png`) zit de uitvoerbak boven in het
midden: het plaatje staat dus naar het **noorden** getekend. De viewer draait
hem daarop mee; zie `NATIEF` in `factosim/viewer.py`.

Ons 1×1-model is daar het gedegenereerde geval van: één tegel in de kijkrichting.
Het principe klopt, alleen de schaal niet. Bij Q10 wordt dit concreet: van de
drie tegels aan de gekozen zijde is er precies één de output, niet alle drie.

### N11 · 2026-08-06 · Samenvloeien: de doorlopende belt heeft voorrang (raakt R15)

Koen: in het spel heeft de **lopende** belt altijd voorrang op de belt die er
bij wil komen; de invoeger vult alleen de gaten. Hij stelde voor het voor de
eenvoud afwisselend te doen.

**Mijn advies: neem de echte regel, niet het afwisselen.** Afwisselen is
*duurder*, niet goedkoper — het vraagt een extra toestandsarray ("wiens beurt
is het") en het breekt de determinisme-per-index waar de sim op leunt.
Voorrang voor de doorlopende belt vraagt geen toestand: de bron waarvan de
richting gelijk is aan die van de doeltegel wint, en pas daarna beslist de
index. In `_step_belts` is dat één sorteersleutel erbij:

    sleutel = (dirn[bron] != dirn[doel]) * HW + bron_index

en dan dezelfde `np.minimum.at`. Even vectorieel, even deterministisch, en
het klopt met het spel.

**Bijt nu nergens:** t1 t/m t4 zijn enkele lijnen zonder samenvloeiing. Het is
dus een goedkope fix zonder risico op een meting.

### N12 · 2026-08-06 · De volle belt-lus was géén versimpeling (raakt R18)

Openstaande vraag was of een volledig volgepakte gesloten belt-lus in 1.1
doordraait. **Koen: een volgepakte belt staat stil in het spel.**

Daarmee vervalt een regel uit `ARCHITECTURE.md` §6. Die stond daar als
"bewuste versimpeling: onze volle lus beweegt niet, in het spel wel" — maar het
gedrag is correct, niet versimpeld. Het fixed-point in `_step_belts` doet
precies wat het spel doet. Regel doorgestreept in §6 met verwijzing hierheen.

**Dit is de enige bevinding in de hele nakijkronde waar de sim het beter deed
dan de documentatie beweerde.**

### N13 · 2026-08-06 · De bronlijst van de inserter klopt twee keer niet (raakt R21, R30)

Koen: een inserter pakt van **belts, chests en assembling machines**, en
**nooit uit een mining drill**. Onze R21 heeft het precies andersom op beide
punten:

| Bron | factosim | Echt spel | |
|---|---|---|---|
| Belt met item | ✅ mag | ✅ mag | klopt |
| Furnace / assembler | ✅ mag | ✅ mag | klopt |
| **Drill** | ✅ mag | ❌ mag niet | **fout** — N9 |
| **Chest** | ❌ mag niet | ✅ mag | **fout**, maar zie hieronder |

De drill-fout is een echte bug en wordt gefixt (N9).

De chest-fout is er een van een andere soort: onze chest is een globale teller
en geen inventaris (R29/R30), dus "eruit pakken" bestáát niet in ons model. Het
is dus geen losse bug maar een gevolg van een versimpeling die Koen voor de
tests goedkeurde. **Ze horen samen te veranderen:** zodra de chest een echte
inventaris wordt (fase 4), moet R21 mee, anders ontstaat er een chest waar
items in verdwijnen terwijl hij er wel uit hoort te kunnen leveren.

### N14 · 2026-08-06 · De richting van een furnace is ook in het spel betekenisloos (raakt R26, V7)

Koen bevestigt R26. Dat is meer dan een vinkje: het betekent dat §7A **geen
sim-fout** is — onze furnace gedraagt zich correct.

Het probleem dat overblijft is puur de **actieruimte**: we bieden de agent vier
richtingen aan voor furnace, assembler en chest terwijl er maar één betekenis
is. 1296 van de 3456 bouwacties zijn daardoor duplicaten. De fix hoort dus in
`env.py` (richting weglaten uit de actie voor die drie types), niet in
`sim.py`. Dat verkleint de actieruimte van 3457 naar 2161 en breekt bestaande
checkpoints — dus een experiment met baseline, zoals V7 al zei.

### N15 · 2026-08-06 · Eén actie plaatst een hele footprint (raakt R33, R34)

Koen: in het spel plaatst één handeling het hele gebouw, ongeacht de grootte —
een 3×3 kost evenveel als een 1×1. En de plaatsing is alleen geldig als de
**volledige** oppervlakte vrij is.

Goed nieuws voor Q10: de actieruimte hoeft niet te groeien als entiteiten
groter worden. Eén cel blijft het **ankerpunt**, en de footprint volgt uit het
type. Een 3×3-drill kost dus één beurt, geen negen — het bouwbudget van 6 of
24 beurten blijft betekenen wat het nu betekent.

Voor `place()` betekent dat twee wijzigingen, geen herontwerp:
- geldigheid: alle tegels van de footprint leeg (nu: één tegel)
- schrijven: de hele footprint bezetten, met één ankercel die de output draagt

### N16 · 2026-08-06 · De agent kan niet zeggen dat hij klaar is (raakt R40, R43, R46)

Drie opmerkingen van Koen die één probleem blijken te zijn.

**R40 — er is geen "ik ben klaar"-actie.** Actie 0 is "niets doen", en de
episode loopt altijd het volle aantal beurten uit. Als we er een toevoegen,
moet die de **bouwfase** beëindigen terwijl de wereld de resterende ticks
gewoon uitloopt — anders levert stoppen minder productie op en zal de agent
hem nooit gebruiken.

**R43 — het beurtnummer ontbreekt.** Mijn formulering was te ruim: wat de
agent eerder bouwde ziet hij wél, want het staat op het bord. Wat écht
ontbreekt is hoeveel beurten hij nog heeft. Op t1 (6 beurten, 1 nodig)
onschadelijk; op t4 (24 beurten) wil je vroeg ander gedrag dan laat. Fix is
één observatiekanaal met `t / build_steps`.

**R46 — de boete is verwaarloosbaar, en toch niet het probleem.** Gemeten:

| | Illegale zetten |
|---|---|
| Random speler | 20 % (1,19 van 6 beurten) |
| Agent die elke beurt dezelfde zet herhaalt | 83 % |
| **Gemeten in de SC1-run** | **26–66 %** |

Een random speler betaalt over een hele episode 0,059 aan boetes, tegen ~31
beloning bij succes — 0,2 %. Verwaarloosbaar, ja.

Maar de getrainde policy is *illegaler dan random*, en dat past niet bij "de
boete is te laag". Het past wél bij: de agent heeft de juiste zet geleerd, doet
hem in beurt 1, en herhaalt hem daarna vijf keer op een cel die nu bezet is.
Dat is een hypothese — hard maken vraagt de checkpoint, die op de
trainings-PC staat — maar de gemeten 26–66 % ligt precies tussen random (20 %)
en volledig herhalen (83 %).

**Advies: de boete nu níét verhogen.** Als de hypothese klopt, is een hogere
boete symptoombestrijding: de agent leert dan no-op'en in plaats van
herhalen, en we zien het probleem niet meer zonder het op te lossen. Er is ook
een echt risico — 21 % van alle plaatsingen is op stap 1 al illegaal, dus een
zware boete onderdrukt exploratie precies waar die nodig is.

**Volgorde: eerst de klaar-actie en het beurtnummer, dan `illegal_rate`
opnieuw meten, dan pas over de boete beslissen.** Die twee horen in één
experiment — beide raken de codering in `env.py` en beide breken bestaande
checkpoints, net als de richting-fix uit N14.

### N17 · 2026-08-06 · Bouwkosten en slopen bestaan wel, bewust uitgesteld (raakt R36, R37)

Koen: bouwen kost in het spel erts, platen en tandwielen, en je kunt gebouwen
weer weghalen. Beide bewust nog niet in de sim — "dat is niet de moeilijkheid
die we nu willen bouwen".

Vastgelegd omdat het twee open punten scherpstelt:
- **V2** (gratis bouwen) is dus geen ontwerpfout maar een uitgestelde stap, en
  het is uiteindelijk de plek waar de gratis tweede drill uit F5.2 verdwijnt —
  niet bij de entiteitsgroottes (N1).
- **V10** (niets kan gesloopt worden) is strenger dan het spel. Eén
  misplaatsing blokkeert bij ons een cel permanent, terwijl een speler hem
  gewoon weghaalt. Dat maakt t2 t/m t4 zwaarder dan Factorio zou zijn.

### N18 · 2026-08-06 · Een inserter kan niet op de grond leggen (raakt R21, R30)

Koen: in Factorio 1.1 kan een inserter een item **op de grond** leggen en er
weer een van oppakken. Een rij inserters kan daardoor erts van de drill tot
de kist verplaatsen zónder één belt — legaal, maar het bottleneckt bij grote
doorstroom en niemand bouwt zo.

**In de sim kan dat niet.** `sim.py:251` pakt alleen op van een belt, furnace
of assembler, en legt alleen neer op een belt, machine of chest. Er bestaat
geen "item op de grond": de `item`-array heeft alleen betekenis op
belttegels.

Toegestaan onder [DEC-14](../.context/decisions.md) — dit is **strenger** dan
het spel, en dat is de veilige kant. Vastgelegd omdat het twee dingen doet:

- **Het houdt de belt-taken zuiver.** Een taak "alle belts ontbreken" heeft
  in de sim precies één soort oplossing. Zou de inserter-ketting wél kunnen,
  dan meet die taak transport in het algemeen en niet de belt — en dat zou je
  pas merken door naar de gebouwde layout te kijken.
- **Het is een kandidaat voor fase 3.** Bij blueprint-export is een geleerde
  layout altijd geldig (we laten minder toe dan het spel), maar de agent
  kent een legale bouwvorm niet. Pas relevant als doorvoer meetelt.

