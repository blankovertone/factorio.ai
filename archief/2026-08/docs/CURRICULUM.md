# Curriculum — de basisladder

**Bron voor:** wat elke leertaak vraagt, langs welke assen het moeilijker
wordt, en hoe ver we staan. De tasks zelf staan in
[`factosim/tasks.py`](../factosim/tasks.py) — dat is de code-bron; dit
document legt de bedoeling en de stand vast.

Fasering op projectniveau: [`ROADMAP.md`](ROADMAP.md). Meetresultaten:
[`FINDINGS.md`](FINDINGS.md). Begrippen: [`METRICS.md`](METRICS.md).

> **Deze ladder vervangt de oude t1–t4** (DEC-15). Die combineerde vanaf de
> eerste task meerdere componenten, en [F11](FINDINGS.md) toonde dat een
> vaste opzet een gememoriseerde zet oplevert in plaats van een vaardigheid.
> De metingen aan de oude ladder blijven in `FINDINGS.md` staan — ze zijn de
> reden voor deze herstart.

---

## Naamgeving

Tasks heten **`B.001`**, `B.002`, … — met voorloopnullen, en **zonder
beschrijving in de naam**. Wat een task doet staat hier en nergens anders;
een naam als `B.002_belt_variabel` zou dezelfde informatie een tweede keer
vastleggen en bij elke wijziging uit de pas gaan lopen.

In code is dat `TASKS["B.001"]` (de sleutel die je intypt) met functienaam
`b001`.

### Twee lijnen: B bouwt geheugen op, E kijkt ernaar

| | Wat het is | Doet het met het geheugen |
|---|---|---|
| **`B.xxx`** | een **task** van de ladder | **schrijft** — traint en levert een checkpoint op |
| **`E.xxx`** | een **experiment** op wat er al ligt | **leest alleen** — raakt nooit een checkpoint aan |

Dat onderscheid is geen administratie maar een werkregel. Een experiment dat
onderweg het geheugen van de ladder bijwerkt, meet zichzelf: je weet daarna
niet meer of het verschil van de vraag kwam of van de meting.

**Een E mag trainen; wat hij traint is wegwerp** (verruimd 2026-08-07). De
oorspronkelijke regel was *"nooit via `train()`"*, en daar liep E.002 op vast:
een reward-wijziging is alleen te meten door ermee te trainen. De kern van de
regel blijft overeind in deze vorm:

> Een E-run schrijft naar zijn eigen runmap en wordt **nooit** `--init` voor
> een B-task. Wat de ladder in gaat, komt uitsluitend uit B-runs.

Zo blijft het geheugen van de ladder schoon, ook als een E onderweg gewichten
produceert. Een E die alleen evalueert (zoals E.001) is daarmee gewoon het
eenvoudige geval.

Praktisch: een E-run heet `E.xxx` in de mapnaam, zodat bij het zoeken naar een
warm start meteen zichtbaar is dat hij niet in aanmerking komt.

| | Wat | Script | Stand |
|---|---|---|---|
| **E.001** | Coördinaat of concept? Het gat van B.001 verschuiven en kijken of de policy meegaat | `scripts/q9_gap.py` | ✅ gedaan — uitkomst **F11**, en negatief: de policy had (7,5) gememoriseerd |
| **E.002** | Klaar-bonus op B.002, warm vanaf B.001 | `train.py --klaar-bonus 3.0` | ❌ **mislukt, en leerzaam** — `klaar_rate` bleef 0,0000. Niet de bonus was te klein: de warm start had P(KLAAR) op 2,8 × 10⁻¹⁰ gedrukt, dus de actie werd nooit gesampled (**F25**). Bijvangst: **F26** |
| **E.003** | Zelfde bonus, maar **vanaf B.001** en from scratch — dan is de policy nog bijna uniform en wordt `KLAAR` wél geprobeerd | `train.py --task B.001 --klaar-bonus 3.0` | ✅ **werkt** — 2 van 3 seeds bij 200k, 3 van 3 bij 400k met `klaar_beurt` op het minimum (**F27**) |
| **E.004** | Klaar-bonus proportioneel aan de opbrengst in plaats van een drempel | — | ❌ **niet uitgevoerd**: de opbrengst op B.002 is `[0]` of `26`, ook met `settle_ticks=0`, dus proportioneel = drempel (**F28**). De controlerun die eruit voortkwam staat in **F29** |

> Het oorspronkelijke E.002 (transfer warm versus koud) is vervallen met
> DEC-18 en had nooit een meting; het nummer is daarom hergebruikt.

E.001 was al uitgevoerd voordat de nummering bestond; hij krijgt zijn nummer
met terugwerkende kracht. Een nummer ligt vast zodra er een meting aan hangt.

---

## Stand van de ladder

Bijwerken na elke afgeronde run. "Beste resultaat" is `frac_nonzero` over
minstens 3 seeds, met de runmap erbij.

De ladder telt **vier** tasks. Elke task wordt warm gestart vanaf de vorige
(DEC-18); koude runs zijn er niet meer.

| Task | Werelden | Status | Vloer & plafond | Beste resultaat | Run |
|---|---|---|---|---|---|
| B.001 | 1 | ✅ **gehaald** | [F27](FINDINGS.md) | **0,998** (3 seeds, 400k, mét klaar-bonus) | `2026-08-07-B.001-klaar-400k` |
| B.002 | 5 | ✅ **gehaald** | [F30](FINDINGS.md) | **14/15 posities** (3 seeds, 1M, warm) | `2026-08-07-B.002-klaar-1M` |
| B.003 | 10 603 | 🔨 gebouwd | [F21](FINDINGS.md) | — | — |
| B.004 | 185 × 2 uitgangen | 🔨 gebouwd | [F32](FINDINGS.md) | — | — |
| B.005 | 2 268 opzetten | 🔨 gebouwd | vloer 0,038 · plafond 1,000 | — | — |

> **B.003 loopt vast op ~0,3** en dat is niet met budget, warm start,
> bordgrootte of een dichter signaal op te lossen (F31, F33, F34). De kern:
> B.001 t/m B.003 zijn *intrinsiek binair* — één tegel ernaast is even
> waardeloos als de verste hoek. **B.005 is de eerste opbouwtaak**: daar
> brengt elke correcte belt het erts een tegel verder, dus daar bestaat wél
> een tussentoestand om te belonen.

**De ladder groeit taak voor taak** ([DEC-22](../.context/decisions.md)). Tot
2026-08-08 stonden B.004 t/m B.013 hier al kant-en-klaar, gebouwd vóór er één
van getraind was. Ze zijn weggehaald: welke task ná B.004 zinvol is, hangt af
van wat B.003 en B.004 opleveren. Een ladder die vooruitloopt op zijn eigen
resultaten is geen ladder maar een gok.

De metingen aan die verdwenen tasks blijven in `FINDINGS.md` staan (F13, F15,
F18, F21) — ze zijn nog steeds waar over de wereld zoals die toen was, en ze
onderbouwen waarom bepaalde ontwerpkeuzes gemaakt zijn. **Let op: `B.004`
betekende daar iets anders dan nu**; zie de noot bij F18.

De cijfers zelf staan in `FINDINGS.md` en worden hier niet herhaald: één
getal op twee plekken is één getal dat gaat afwijken.

**De kolom "werelden" is de belangrijkste van deze tabel.** Een task met 81
werelden kan uit het hoofd geleerd worden door een netwerk met 20 M
parameters; een hoge score bewijst dan niets over zoekgedrag. Sinds
[DEC-20](../.context/decisions.md) variëren ook de kolommen mee, wat die
ruimte 28× vergrootte. Meet hem opnieuw als je iets aan de opzet verandert —
het script staat in F20.

**Alle vloeren worden binnen het palette gemeten** (DEC-16). De oude,
ongemaskeerde cijfers staan in F13/F15 en zijn te reproduceren met
`baselines.py --palette off`.

Legenda: 💡 idee · 📋 gespecificeerd · 🔨 gebouwd, vloer en plafond gemeten ·
🔄 training loopt · ✅ gehaald · ❌ gefaald met een conclusie.

---

## Hoe een task tot stand komt

Vaste werkverdeling, zodat een misverstand over een task nooit een
trainingsrun kost:

1. **Koen** beschrijft wat de test moet doen, in gewone taal.
2. **Claude** schrijft de task uit in het sjabloon hieronder en toont hoe de
   startpositie eruit gaat zien — **in tekst en beeld, zonder code**.
3. **Koen** kijkt of de logica en de complexiteit kloppen.
4. **Claude** bouwt hem pas dan: `factosim/tasks.py` + een test die bewijst
   dat de task oplosbaar is + vloer (random) en plafond (scripted) gemeten.
5. **Koen** bekijkt de scripted oplossing in de viewer en zegt of dít de test
   is die hij bedoelde.
6. Pas daarna gaat er een training tegenaan.

> **Eén task tegelijk.** Een opdracht als "werk uit tot B.013" betekent stap
> 2 voor alle tasks — niet stap 4 voor alle tasks. Op 2026-08-06 zijn er
> elf achter elkaar gebouwd en gemeten vóór Koen ze kon nakijken; daardoor
> lag er werk dat mogelijk terug moet in plaats van dat het nooit gemaakt
> was. Bouwen loopt nooit vooruit op goedkeuring.

**Een task zonder gemeten vloer én plafond bestaat niet.** Dat is geen
formaliteit: op 2026-08-06 stond de plafondkolom van de Q9-meting op nul, en
dat was het enige signaal dat de meetopstelling stuk was in plaats van de
policy. Dezelfde dag ving de plafondkolom een tweede fout — zie F13.

---

## De assen

Elke task voegt er **één** toe. Twee tegelijk en een mislukking is niet meer
toe te wijzen.

| As | Waarden | Waarom apart |
|---|---|---|
| **Component** | belt · inserter · drill · kist · furnace | isoleren wat er geleerd wordt |
| **Hoeveel** | er ontbreekt er één · ze ontbreken allemaal | alleen zinvol voor de belt (6 stuks) en voor de inserter in de plaatketen (2 stuks); van de rest staat er maar één in de keten |
| **Waar** | vaste plek · varieert per episode | F11: zonder variatie leert het model een coördinaat |
| **Opzet** | vast · alleen het ertsveld · ertsveld én kist | de keten ligt niet meer op een bekende plek — **en beweegt mee**, zie hieronder. Sinds DEC-20 verspringt zowel de rij als de **kolom**; met alleen rijen waren er maar 81 opzetten en dat is uit het hoofd te leren (F20) |
| **Keten** | erts (drill→belt→inserter→kist) · plaat (met furnace) | de furnace vraagt een langere keten en `target_item=PLATE` |
| **Palette** | alleen wat de task weglaat · breder | zie hieronder — sinds 2026-08-07 |

**Variabele opzet** betekent: het ertsveld en de kist staan allebei op een
willekeurige rij **én kolom** die geometrisch past — ertsveld op kolom 0–6,
kist op 5–11, met minstens één belttegel ertussen. Alle geldige combinaties
staan in `tasks.OPZETTEN` (2 268 stuks) en een task trekt daar uniform uit.
Liggen drill en kist op verschillende rijen, dan moet de belt een bocht van
90° maken. Dat kan de sim —
geverifieerd 2026-08-06 met een handgebouwde L-keten: 37 erts in 1200 ticks,
twee hoeken. Let op dat een bocht voor de agent **twee** zetten is die samen
moeten kloppen: de hoektegel krijgt de richting waar het item heen moet, niet
waar het vandaan komt.

---

## Het palette — welke stukken een task uitdeelt

**Een task geeft de agent alleen de onderdelen die hij nodig heeft.** B.001
laat één belt weg, dus B.001 deelt alleen belts uit. B.012 laat belt én
inserter weg en deelt allebei uit.

**De aanleiding is gemeten, niet bedacht.** De smoke run van 2026-08-07 loste
B.001 op met een **inserter** op (7,5) in plaats van een belt: die pakt van de
belt ervoor en zet neer op de belt erna, en overbrugt zo het gat. Werkt prima
— 27 erts tegen 26 van de scripted agent — maar dan leert de task niet wat
er op het etiket staat (F17.1).

**Mechaniek: action masking, geen kleinere actieruimte.** De policy houdt zijn
2162 logits; wat niet in het palette zit gaat op de laagst mogelijke waarde vóór
het sampelen (`env.action_mask()`, toegepast in `ppo.py` en in
`random_actions`). Zo blijft de netwerkvorm gelijk over alle tasks en blijft
warm start één `load_state_dict` — een eigen actieruimte per task zou van
elke overgang een migratie maken.

**Het palette volgt uit de task zelf**, het staat niet apart ingesteld:
`_task(weglaten=..., extra=...)` leidt het af. Verbreden kan dus alleen door
`weglaten` te verbreden, en daarmee is het een echte as in plaats van een
instelling die je kunt vergeten mee te veranderen. De invariant staat als test
in `tests/test_palette.py`: de scripted agent mag geen enkele actie kiezen die
het masker tegenhoudt — anders is de task onoplosbaar.

**Wat het kost.** Je verliest een ontdekkingskanaal: die inserter-brug is
geldig Factorio en creatiever dan het script. Vroeg sturen, later loslaten —
dat is de ruil. En elke vloer moest opnieuw: een random agent die over de
volle actieruimte gokt is geen vergelijkingspunt meer voor een gemaskeerde
policy (F18).

---

## De tasks

### B.001 ✅

| | |
|---|---|
| **Wat deze test doet** | de hele keten staat er, precies één belttegel is weggelaten. De agent hoeft alleen dat gat te dichten |
| **Ertsveld** | vast — rijen 7–8, kolommen 1–2 |
| **Kist** | vast — (7,9) |
| **Voorgebouwd** | drill (7,1) → belts (7,2)–(7,7) → inserter (7,8) → kist (7,9), **behalve** de belt op (7,5) |
| **De agent moet** | één belt op (7,5), richting oost |
| **Assen** | component belt · er ontbreekt er één · vaste plek · vaste opzet · ertsketen |
| **Juiste zetten** | 1 |
| **Beurtenbudget** | 6 |
| **Palette** | belt |
| **Vloer & plafond** | gemeten, [F18](FINDINGS.md) (met palette); [F3](FINDINGS.md)/[F12](FINDINGS.md) zijn de oude, ongemaskeerde cijfers |
| **De vraag** | Leert het systeem überhaupt iets? Niets meer. |
| **Status** | ✅ gehaald — 1,000 ± 0,000 over 3 seeds (F5.1). **Maar F11: het is een gememoriseerde coördinaat, geen zoekgedrag** |
| **Code** | `tasks.b001`, sleutel `B.001` |

De scripted oplossing:

```
       0   1   2   3   4   5   6   7   8   9
  7   .  D>. b>. b>. b>.  .  b>. b>. i>. C .
  8   .   :   :   .   .   .   .   .   .   .
                          ^ dit gat moet gedicht
```

Dit is de enige task waar willekeurig bouwen af en toe per ongeluk scoort.
Dat is de bestaansreden: zonder variatie in de beloning is er geen gradient
(F3, DEC-01 — vervallen, zie DEC-15).

### B.002 🔨

| | |
|---|---|
| **Wat deze test doet** | zelfde keten als B.001, maar elke episode ontbreekt een **andere** belttegel. De agent kan geen vaste zet meer onthouden — hij moet kijken waar het gat zit |
| **Ertsveld** | vast — rijen 7–8, kolommen 1–2 |
| **Kist** | vast — (7,9) |
| **Voorgebouwd** | dezelfde keten, met één willekeurige belt uit (7,2)–(7,7) weggelaten |
| **De agent moet** | één belt op de ontbrekende plek, richting oost |
| **Assen** | component belt · er ontbreekt er één · **plek varieert** · vaste opzet · ertsketen |
| **Juiste zetten** | 1 |
| **Beurtenbudget** | 6 |
| **Palette** | belt |
| **Vloer & plafond** | gemeten, [F18](FINDINGS.md) — de vloer blijft staan, dus B.002 is **zelfstandig leerbaar**: warm start van B.001 is geen voorwaarde, wel de interessante vergelijking |
| **De vraag** | Is B.001 iets waard? Dit is de directe tegenproef op F11 |
| **Status** | 🔨 gebouwd en gemeten, wacht op visuele goedkeuring |
| **Code** | `tasks.b002`, sleutel `B.002` |
| **Nakijken** | `python scripts/trace_episode.py --task B.002 --seed 0` (varieer de seed — het gat hoort te verspringen) |

**Waarom dit de tweede task is en niet een latere.** B.001 staat op
"gehaald", maar F11 liet zien dat het model een coördinaat memoriseerde. Deze
task bepaalt of dat resultaat betekenis had. Er verandert precies één ding
ten opzichte van B.001 — waar het gat zit — dus een mislukking is
ondubbelzinnig toe te wijzen.

### B.003 🔨

| | |
|---|---|
| **Wat deze test doet** | zelfde opgave als B.002, maar nu verspringt de hele opzet: ertsveld én kist staan op een willekeurige rij **én kolom** |
| **Palette** | belt |
| **Werelden** | **10 603** — hier past geen tabel meer in (F20, F21) |
| **De agent moet** | één belt, op de plek die per wereld verschilt |
| **Juiste zetten** | 1 · **Budget** 6 |
| **Vloer & plafond** | [F21](FINDINGS.md) |
| **De vraag** | **Zoekt hij, of kent hij antwoorden?** B.002 heeft vijf werelden en die bleken alle vijf uit het hoofd te kunnen (F30). Bij tienduizend kan dat niet meer |
| **Code** | `tasks.b003` |

De eerste task waar memoriseren aantoonbaar onmogelijk is, en daarmee de
scherpste toets op zoekgedrag die de ladder heeft.

### B.004 🔨 — de plaatketen: waar horen de inserters?

| | |
|---|---|
| **Wat deze test doet** | de hele plaatketen staat er — drill, belts, furnace, coal-toevoer, kist — behalve de **twee inserters** die het erts in de furnace doen en de platen eruit halen |
| **Palette** | inserter (576 acties) |
| **Doel-item** | **plaat**, niet erts — de eerste task met een furnace |
| **Opzet** | variabel: drill, furnace en kist verspringen; 185 geldige combinaties |
| **Uitgang** | de platen verlaten de furnace naar **oost of noord**, dus de tweede inserter staat niet elke keer dezelfde kant op |
| **Juiste zetten** | 2 · **Budget** 6 |
| **Vloer & plafond** | [F32](FINDINGS.md) — vloer **0,010 %**, plafond 1,000 (16 platen) |
| **De vraag** | Herkent hij waar een machine zijn aansluiting heeft, in plaats van waar een gat in een lijn zit? |
| **Code** | `tasks.b004` |

Idee van Koen (2026-08-08). De furnace is sinds [DEC-23](../.context/decisions.md)
een **burner**: zonder coal staat hij stil. Die brandstof komt uit een kist die
niet leegraakt, met een vaste inserter ertussen — kort en foutloos, zodat
brandstof een gegeven is en geen puzzel. Zonder die keuze waren het drie zetten
geweest.

```
       0   1   2   3   4   5   6   7   8   9  10  11
  5    .   .   .   .   .   .   .   .   C   .   .   .     C = platenkist (uitgang noord)
  6    .   .   .   D   D   D   .   .   ?   .   .   .     ? = te plaatsen
  7    .   .   .   D   D   D  b>.  ?   F   F   .   .     D = drill 3×3
  8    .   .   .   D   D   D   .   .   F   F   .   .     F = furnace 2×2
  9    .   .   .   .   .   .   .   .   i   .   .   .     i = coal-stoker, staat er
 10    .   .   .   .   .   .   .   .   C   .   .   .     C = coal-bron
```

**Twee zetten betekent dat de vloer van de klif valt** (F13): 0,010 % is
praktisch nul. B.004 is dus niet zelfstandig leerbaar en hangt volledig aan de
warm start vanaf B.003.

### Verder dan B.004 💡

**Nog niet gespecificeerd, en dat is de bedoeling** (DEC-22). Welke task
volgt hangt af van wat B.003 en B.004 opleveren — leert hij zoeken bij tien
duizend werelden, en kent hij het verschil tussen belt en inserter? Pas als
die twee antwoorden er zijn, is te zeggen wat de volgende trede moet toetsen.

Wat er hoe dan ook nog ligt, als richting en niet als plan:

- **alle belts tegelijk** — meerdere juiste zetten in één episode. De vloer
  valt dan van een klif (F13), dus dit vraagt warm start
- **de plaatketen met de furnace** — `target_item=PLATE`, twee inserters, een
  langere keten. Dat is geen extra component in dezelfde rij maar een aparte as
- **de eindtrede van de ertsketen**: alleen een ertsveld en een kist, de agent
  bouwt alles. Vloer nul, dus alleen bereikbaar via de ketting

Twee dingen om in de gaten te houden zodra die aan de beurt zijn:

- **Bij "alles bouwen" is de random-vloer nul** (F3, F13). Zulke tasks zijn
  alleen leerbaar met warm start van de task ervoor. Breekt er één, dan staat
  alles erboven stil.
- **De furnace sleept een tweede ketensoort mee.** Reken op een eigen
  vloermeting en een eigen scripted plafond.

**Nummers liggen vast zodra er een meting aan hangt.** B.004 t/m B.013 zijn op
2026-08-08 hergebruikt omdat er nooit iets op getraind was; vanaf de eerste
trainingsrun ligt een nummer vast, want dan verwijzen `FINDINGS.md` en
runmappen ernaar.

---

## Wat de ladder nog niet test

**1. Generalisatie over grid-grootte.** Alles is 12×12 en de coördinaten in
de scripted ketens zijn absoluut. Dat blokkeert niets tot fase 4, maar de
gefactoriseerde actie-head (fase 2) is de voorwaarde om het later te kunnen.

**2. Afwegingen.** Er is per task precies één goede layout, dus geen keuze
tussen sneller, goedkoper of compacter. "Minder belts is beter" is de
bedoeling van Koen, maar telt voorlopig alleen als **rapportagemetriek** en
niet als beloning: een zuinigheidsstraf drukt exploratie precies waar die
nodig is. F5.2 laat zien hoe dat had kunnen misgaan — seed 2 vond de tweede
drill pas doordat zijn entropy opliep, dus doordat hij bleef rondkijken.

**3. Bouwkosten en slopen.** Bouwen is gratis en niets kan weg (N17, V2,
V10). Eén misplaatsing blokkeert een cel permanent, wat de latere tasks
zwaarder maakt dan Factorio zou zijn.

---

## Hoe een leersessie eruitziet

```powershell
# de task visueel nakijken vóór er getraind wordt
python scripts/trace_episode.py --task B.001 --alle-stappen

# de run zelf -- minstens 3 seeds, anders is het een anekdote
python scripts/train.py --task B.001 --seeds 0 1 2 --total-steps 500000

# de curves lezen
python scripts/plot_run.py experiments/runs/<naam>
```

Daarna, in deze volgorde:

1. `README.md` in de runmap invullen: hypothese, uitkomst, conclusie.
2. Regel in [`FINDINGS.md`](FINDINGS.md) — ook als het misging.
3. Statustabel hierboven bijwerken.
4. Entry in `.context/JOURNAL.md`.

Procedure in detail: `.claude/skills/rl-experiment/SKILL.md`.

---

*Last Updated: 2026-08-06*
