# H-ladder — de kist ligt niet meer op de lijn

**Status:** ontwerp, nog niet gebouwd · **Opgesteld:** 2026-08-09 ·
**Voorstel van:** Koen

Dit document beschrijft de volgende leerladder ná de G-reeks, plus de
verificaties die er al voor gedaan zijn. Het is een **ontwerp**: wat hier
staat is niet gemeten tenzij er expliciet een getal met een run bij staat.

---

## 1. Waarom de G-ladder klaar is

| task | afstand | frac_nonzero | vloer | factor |
|---|---|---|---|---|
| G.001 | 3 | 1,0000 | 0,0835 | 12,0× |
| G.002 | 4 | 0,9893 (seed 1) | 0,0273 | 36,2× |
| G.003 | 6 | 0,9998 | 0,0051 | **195,0×** |

G.003 is warm gestart vanaf G.002 seed 1 en stond **bij de eerste meting op
6k steps al op 0,9570**. Er is daar vrijwel niets bijgeleerd — de policy kon
het al.

> **Wat de agent geleerd heeft is niet "leg vier belts" maar "leg belts door
> tot je de kist raakt".** Dat gedrag is afstandsonafhankelijk, en daarmee is
> de afstand-as uitgemeten: acht of tien tegels meet niets nieuws meer.

### De koude controlegroep

Zonder koude vergelijking zegt "warm haalt 0,9998" niets over transfer — dan
kan G.003 gewoon een makkelijke task zijn. Daarom is hij ook from scratch
gedraaid:

| G.003, 1M steps | frac_nonzero | ×vloer |
|---|---|---|
| koud | 0,2410 | 47,0× |
| warm (`--init`) | **0,9998** | **195,0×** |

Zelfde task, zelfde vloer (0,0051), zelfde hyperparameters. **Alleen `--init`
verschilt** — één variabele.

Koud stond de eerste 90k steps op exact 0,0000 en liep daarna vast op 0,22,
vlak vanaf 147k. Dat is ruwweg één van de vier windrichtingen: hetzelfde
faalpatroon als de mislukte G.002-seeds (F49), maar scherper.

> **Warm haalt in 6k steps wat koud in 1M niet haalt.** Niet "sneller" — de
> koude run komt er binnen dit budget niet.

Zie `docs/FINDINGS.md` (F48, F49) voor de G-reeks zelf.

---

## 2. SC2: al inhoudelijk gehaald, formeel nog open

SC2 uit `CLAUDE.md` luidt:

> Transfer werkt: de warme ketting bereikt een task waar de random vloer
> **exact nul** is. Daar leert een policy from scratch per definitie niets
> (geen reward-variatie, geen gradient), dus aankomen ís het bewijs.

De vloer daalt hard met de afstand: 0,0835 → 0,0273 → 0,0051. Bij afstand 8
of 10 is hij naar verwachting exact nul. Eén warme run die daar scoort is het
bewijs, en kost ongeveer acht minuten.

**Maar de koud/warm-vergelijking op G.003 levert inhoudelijk hetzelfde bewijs
al**, en met een controlegroep erbij die op een nul-vloer-task per definitie
niet kan bestaan — daar valt niets te vergelijken, want koud leert er sowieso
niets. Zie §1.

Daarmee is `g004` een formele bevestiging, geen openstaande vraag. Waarde
heeft hij nog wel: hij toetst of de warme policy blijft werken op een afstand
waar hij nooit getraind is, en dat is een andere vraag dan of transfer werkt.
Prioriteit lager dan de H-ladder.

```bash
# afstand 8 of 10 — eerst de vloer meten, die moet 0,0000 zijn
python scripts/train.py --task G.004 --seeds 1 --total-steps 1000000 \
  --dyn-masker --frontier --instroom --klaar-bonus 3.0 --conv-head \
  --init experiments/runs/2026-08-09-1842-G003-warm --name G004-sc2
```

`g004` bestaat nog niet; het is `g001(budget=…, afstand=8)`, één regel naast
`g002`/`g003`. Budget ongeveer twee keer de minimale ketenlengte, zoals bij
de andere G-tasks.

---

## 3. Wat al geverifieerd is (niet opnieuw doen)

### 3.1 De simulator kan bochten — ook 180°

Gemeten op 2026-08-09 met een los scriptje op `FactoSim`, drie gevallen:

| geval | opzet | uitkomst |
|---|---|---|
| bocht 90° | belt oost, oost, **noord**, noord, noord | item bereikt het einde |
| U-bocht 180° | oost, oost, **noord**, noord, **west**, west, west | item bereikt het einde |
| hele keten | drill → belt → **bocht** → inserter → kist | 19 erts in de kist na 600 ticks |

Een bocht is dus gewoon "een belt met een andere richting op de volgende
cel" — er is geen apart bochtmechanisme en er hoeft niets aan `sim.py` bij.
**De H-ladder is bouwbaar tot en met het zwaarste geval.**

### 3.2 De reward schrijft geen route voor

Dat is de val die dit ontwerp zou breken: bij een kist naast de lijn zijn er
meerdere geldige routes (eerst horizontaal dan verticaal, andersom, of een
trapje). Als één plan als "het juiste" geldt, straf je correcte oplossingen
af. Nagekeken in de code:

- `_nabijheid_beloning` (`env.py:609`) is de enige plek waar `doel_*`
  reward-invloed heeft, en die begint met `if not self.nabij_bonus`.
  `nabij_bonus` staat op **0.0** in alle G-runs → de term is nul.
- `_tel_ontbrekend` (`tasks.py:53`) voedt `min_zetten`, en dat gaat
  uitsluitend in de **normalisatie** van de klaar-bonus
  (`vroegst = min_zetten + 1`, `env.py:582`).

> **Het doelplan bepaalt de lengte, niet de cellen.** Twee even lange routes
> leveren exact dezelfde reward op. Er hoeft niets aan de reward te
> veranderen — mits `--nabij-bonus` uit blijft. Zet die aan en dit klopt niet
> meer.

### 3.3 `instroom` blijft werken bij een bocht

`_instroom` (`env.py:313`) markeert cellen waar iets naartoe duwt, en kijkt
naar de **doelcel**, niet naar de richting die je daar kiest. Op de bochtcel
mag dus dwars neergelegd worden. Geen aanpassing nodig.

---

## 4. De parametrisering: de hoek van de kist

Koens voorstel, herschreven als één as. De kist schuift over een cirkel rond
de drill:

```
        180°  ┌───┐              0°   recht vooruit   = G.001-G.003, opgelost
              │   │              90°  haaks           = één bocht
   90° ───► [DRILL] ───► 0°      180° recht achteruit = om de drill heen
              │   │
              └───┘  90°
```

Eén as in plaats van twee losse (afstand én offset), en de moeilijkheid loopt
monotoon op. Bij 180° moet de keten om de 3×3 drill heen klimmen — dat dwingt
een omweg af en is de eerste task in het project waar **plannen** nodig is en
niet alleen doorleggen.

**Begin op afstand 3**, zoals G.001 — de kortste keten waar de policy op
getraind is. Met een offset van 1 komt de Manhattan-afstand op 4, dus vier
belts te leggen. De afstand-as is al bewezen (§1) en hoeft niet mee te
bewegen; hij is er alleen om de keten kort te houden terwijl het bochtgedrag
geleerd wordt.

---

## 5. Wélke regel heeft hij geleerd? — **beantwoord: B**

> **UITKOMST (2026-08-09).** Het is **hypothese B**. De warme policy begon
> H.001 op **0,3516 met entropie 0,040** — exact 4 van de 12 patronen, dus
> alleen de offset-0-werelden, en volledig deterministisch. Geen enkele bocht.
>
> | H.001 | 1M | 2M | 4M | 5M | 6M |
> |---|---|---|---|---|---|
> | **koud** | **0,4539** | **0,6289** | **0,6479** | **0,6848** | **0,6926** (10,7×) |
> | warm (`--init` vanaf G.003) | 0,3926 | 0,4519 | — | 0,4873 (7,5×) | — |
> | *rechtdoor-plafond (4/12)* | *0,3333* | | | | |
>
> Op **elk** gelijk budget wint koud. **De warme keten verliest hier voor het
> eerst**, en protocolstap 3 wijst dus koud aan.
>
> **Het afleren is geen opstartkost maar een blijvende handicap.** Warm kreeg
> 3M extra steps (2M → 5M) en won daarmee +0,035; zijn laatste venster zakte
> naar +0,08×. Het gat van 0,20 bleef staan. De opleving die warm vlak vóór
> die verlenging liet zien (+0,59× tegen +0,34× voor koud) was een
> schommeling, geen keerpunt — één venster is hier geen trend.
>
> **Het mechanisme staat in de entropie**: 0,18 bij warm tegen 0,50 bij koud,
> en die van warm bewoog sinds 1M niet meer. Een policy die deterministisch
> binnenkomt op de verkeerde regel herstelt zijn exploratie niet vanzelf; hij
> houdt een derde van de zoekruimte van een koude policy, miljoenen steps
> lang.
>
> ⚠️ **Dit is één seed per tak.** Op G.002 was de spreiding tussen seeds 0,24
> — grόter dan dit gat van 0,20. Zolang de twee extra seeds per tak er niet
> zijn, is dit een sterke aanwijzing en geen bevinding. Zie §6.3b.
>
> **De regel die hieruit volgt:**
>
> | de nieuwe task vraagt… | transfer |
> |---|---|
> | hetzelfde gedrag (G.002 → G.003: langer rechtdoor) | **gratis** — 0,957 bij de eerste meting |
> | ander gedrag (G.003 → H.001: bochten) | **een last** — kost meer dan het oplevert |
>
> Dat verklaart achteraf ook waarom G.003 gratis kwam: zes tegels rechtdoor
> is nog steeds rechtdoor. De ladder tot en met G.003 heeft nooit iets anders
> gevraagd dan één gedrag, en heeft dus nooit getoetst of de policy het doel
> las.

De redenering die tot deze meting leidde, hieronder bewaard — ze geldt bij
elke volgende trede opnieuw.

De warme policy lost G.001–G.003 op. Maar **welke** regel hij daarvoor
gebruikt is nooit gemeten, en er zijn er twee die álle G-resultaten even goed
verklaren:

| | regel | voorspelling op H.001 |
|---|---|---|
| **A** | "bouw naar de kist" — doelgericht | scoort meteen op de meeste offsets |
| **B** | "bouw rechtdoor in de drillrichting" | scoort alleen waar offset 0 is |

Op de hele G-ladder viel "naar de kist" **altijd** samen met "rechtdoor", dus
geen enkele run tot nu toe onderscheidt ze. H.001 is de eerste task die dat
wel doet — dat is de eigenlijke waarde ervan, los van de bocht.

Het verschil bepaalt wat een warme start waard is:

- **Is het A**, dan is warm starten puur winst: een kist naast de lijn is een
  variatie op iets bekends.
- **Is het B**, dan is de warme start deels een **last**. Hij brengt een
  sterke prior "rechtdoor" mee die afgeleerd moet worden, en dat is duur: de
  overgang B.001 → B.002 kostte 250k steps aan het afbreken van precies zo'n
  vuistregel.

> **Houd daarom offset 0 in de mix** (−1, 0, +1 en niet alleen ±1). Dan blijft
> rechtdoor lonend waar het klopt en hoeft de policy niet af te leren maar uit
> te breiden. Alleen ±1 aanbieden dwingt hem zijn beste regel te verwerpen.

---

## 6. De tredes en het runprotocol

### 6.1 Hoe het eerste speelveld eruitziet

H.001, richting oost, afstand 3. Drill 3×3 met anker (2,0), uitvoer op (3,3).
`D` = drill, `→` = belt die er al ligt, `I` = inserter, `K` = kist,
`?` = wat de agent legt.

**Offset 0 — dit is G.001, ter vergelijking:**

```
 kol    0   1   2   3   4   5   6   7   8
rij 2   D   D   D   ·   ·   ·   ·   ·   ·
rij 3   D   D   D   →   ?   ?   ?   I   K
rij 4   D   D   D   ·   ·   ·   ·   ·   ·
```

**Offset +1 — de kist zakt één rij, en de keten moet afbuigen:**

```
 kol    0   1   2   3   4   5   6   7   8
rij 2   D   D   D   ·   ·   ·   ·   ·   ·
rij 3   D   D   D   →   ?   ?   ?   ·   ·
rij 4   D   D   D   ·   ·   ·   ?   I   K
```

Vier belts in plaats van drie: Manhattan `afstand + offset` = 3 + 1. De
inserter staat op (4,7), pakt van (4,6) en zet in de kist op (4,8).

> **Er is meer dan één goede oplossing.** De agent kan laat afbuigen
> (`→ → → ↓` en dan oost) of meteen (`↓` en dan drie keer oost). Beide zijn
> vier belts en leveren **exact dezelfde reward** — zie §3.2. Dat is precies
> de reden waarom het doelplan geen route mag voorschrijven.

Bij offset −1 spiegelt alles naar rij 2, en bij de andere drie
windrichtingen roteert het geheel mee.

### 6.2 De tredes

| task | wat verandert | patronen |
|---|---|---|
| H.001 | kist 1 tegel naast de lijn (offset −1, 0, +1) | 4 × 3 = 12 |
| H.002 | offset −2 … +2 | 4 × 5 = 20 |
| H.003 | kist haaks (90°), beide kanten | 4 × 2 |
| H.004 | kist achter de drill (180°) | 4 |

Budget per trede ongeveer twee keer de Manhattan-afstand (afstand + offset),
in lijn met de G-tasks.

### 6.3 Het protocol per trede (Koen, 2026-08-09)

**1. Koud eerst, op het kleinste veld.** Draai de trede from scratch en kijk
of er überhaupt vooruitgang is. Dit is meteen de baseline waar de warme run
tegen afgezet wordt — zonder die vergelijking zegt een warm getal niets, zoals
G.003 liet zien (§1).

**2. Daarna warm**, vanaf de beste checkpoint van de vorige trede.

**3. Dan pas beslissen** met welke van de twee de ladder verdergaat.

> Dit protocol beantwoordt de A/B-vraag uit §5 als bijproduct. Wint warm ruim,
> dan draagt de geleerde regel over (A-achtig). Wint koud, of lopen ze gelijk,
> dan zit de prior in de weg (B-achtig) en is de warme keten op déze overgang
> geen versnelling.
>
> **Op H.001 uitgevoerd en het werkte** — koud 0,4539 tegen warm 0,3926, zie
> §5. Houd deze stap dus aan bij elke trede; hij kost één extra run en
> voorkomt dat er een halve ladder op een verkeerde prior gebouwd wordt.

**Kijk bij de warme run naar de entropie in de eerste iteratie.** Start die
onder ~0,1, dan komt er een uitgeconvergeerde policy binnen die eerst moet
afleren voordat er iets bij kan. Op H.001 was dat 0,040 en de hele run stond
in het teken van dat afleren. Dat is vooraf zichtbaar, niet pas achteraf.

### 6.3b De volgorde bij een beslissing (Koen, 2026-08-09)

Eén seed beslist niets, maar drie seeds van beide takken kosten zes runs. De
gekozen volgorde houdt dat betaalbaar:

1. **Eerst de leidende seed uitmelken** met `--resume` tot de groei stagneert
   (venstertabel hierboven). Pas dan weet je wat die tak werkelijk haalt in
   plaats van waar hij toevallig stond bij 1M.
2. **Daarna twee extra seeds van elk**, om te zien of het verschil een trend
   is of een uitzondering.

> Dit is niet overdreven voorzichtig. Op G.002 lag de spreiding tussen seeds
> op 0,7534 / 0,9893 / 0,7554 — groter dan het verschil tussen koud en warm
> op H.001 (0,4539 tegen 0,3926). **Zonder meerdere seeds is dat verschil dus
> niet te onderscheiden van toeval.**

**Vraag bij die seeds meteen de uitsplitsing per offset op**, niet alleen het
totaal. Op G.002 verschilde per seed wélke windrichting wegviel (F49), en
alleen de uitsplitsing liet dat zien — het gemiddelde las als een structureel
tekort terwijl het een muntworp was. Hetzelfde kan hier per offset gebeuren:

| | offset −1 | offset 0 | offset +1 |
|---|---|---|---|
| warm (gemeten) | ~0 % | ~100 % | ~0 % |
| koud | ? | ? | ? |

Van warm is dit bekend uit de startwaarde 0,3516 bij entropie 0,040 — exact
4 van de 12 patronen. Van koud niet: 0,4539 kan "alle rechte plus een derde
van de bochten" zijn, maar net zo goed een heel andere verdeling met hetzelfde
totaal.

**4. Klein = een korte keten, niet een klein bord** (Koen, 2026-08-09).

> H.001 begint op **afstand 3** — hooguit drie belts te leggen, zoals G.001.
> Met de hoek erbij worden dat er vier: de Manhattan-afstand is
> `afstand + offset`. Dat is de as die per trede opgerekt wordt.

Het **bord** blijft ondertussen op 12×12 staan, waar alle G-metingen op
liggen. Dat is een aparte as en die beweegt pas als de hele offset-ladder
zit — zie §6.4 voor waarom dat er een is en geen detail.

**5. Haalt één of meer windrichtingen 0 %, draai dan meer seeds** van dezelfde
opzet vóór je aan de task of de hyperparameters gaat sleutelen. Op G.002 was
dat geen randgeval maar de regel: 2 van de 3 seeds lieten één richting
volledig vallen, en wélke verschilde per seed (F49). Eén seed is op deze
ladder geen meting.

**6. Nog niet op het plafond? `--resume`**, zoals bij G.002. Vergelijk het
laatste 20 %-venster met het voorgaande:

| winst over het venster | actie |
|---|---|
| > +0,15× | +3M steps |
| +0,05 … +0,15× | +2M |
| +0,02 … +0,05× | +1M |
| < +0,02× | stoppen — hij zit vast |

Let bij het stoppen ook op de entropie: zakt die onder ~0,1 terwijl de score
nog ver van het plafond ligt, dan is die seed verloren. Seed 0 op G.002 kreeg
er 2M bij en ging van 75,0 % naar 75,3 %.

**`--resume` is voor dezelfde task, `--init` voor een nieuwe** — `train.py`
weigert een resume met een checkpoint van een andere task, en verwijst dan
zelf naar `--init`. Let op dat `--init <runmap>` de checkpoint van **dezelfde
seed** zoekt: warm starten vanaf `seed1` vraagt dus `--seeds 1`.

### 6.4 Waarom het bord op 12×12 blijft: de critic is grid-gebonden

De conv-kop is gekozen omdat hij met de bordgrootte meeschaalt. Dat geldt voor
de **actor**, maar niet voor het hele netwerk (`ppo.py:110-118`):

| onderdeel | vorm | past op elk bord? |
|---|---|---|
| `actor_ruimte` | `nn.Conv2d(c2, N_PER_CEL, 3)` | ✅ convolutie |
| `actor_speciaal` | `nn.Linear(c2, …)` op `z.mean((2,3))` | ✅ global average pool |
| `critic` | `nn.Linear(c2 * h * w, 1)` op `z.flatten(1)` | ❌ **vaste bordmaat** |

> **Een checkpoint van 12×12 past niet op een groter bord** zonder de critic
> opnieuw te initialiseren. De actor blijft dan bruikbaar, maar de
> waardefunctie moet from scratch — en zonder critic geen bruikbare advantages,
> dus dat kost echte steps.

> ⚠️ **"Schaalt mee" is misleidend zolang `head_dilations` leeg is.** De vorm
> past op elk bord, maar het **bereik** niet: met de standaardinstelling kijkt
> één actie-logit 3 tegels ver (`bereik()` in `ppo.py`). Op een groter bord
> blijft dat 3 — de kop past dan wel, maar ziet een evenredig kleiner deel van
> het bord. Alle G- en H-runs tot 2026-08-10 draaiden zo.
>
> Bordonafhankelijkheid vraagt dus **twee** dingen: een critic zonder vaste
> bordmaat, én een bereik dat met het bord meegroeit (meer dilations). Het
> eerste is een vormprobleem, het tweede een capaciteitsprobleem, en ze zijn
> los van elkaar op te lossen.

Gevolgen voor de volgorde:

- **De offset-as is puur task-werk** — geen wijziging aan het model. Daar zit
  het nieuwe gedrag (bochten), en dat is wat we willen meten.
- **De bord-as vraagt een code-wijziging** en een hertraining van de critic.
  Dat is één apart experiment, geen stap die je vier keer tussendoor neemt.
- **Kleine borden draaien sneller**, dus de dure exploratie hoort daar.

Per trede opschalen zou dus vier keer een critic-hertraining kosten én twee
assen tegelijk bewegen: loopt H.002 vast, dan is niet toewijsbaar of het de
offset was of het bord.

**De fix, als opschalen later aan de orde is:** geef de critic dezelfde
behandeling als `actor_speciaal` — global average pooling en
`nn.Linear(c2, 1)`. Dan is het hele netwerk bordonafhankelijk. Kost eenmalig
het opnieuw leren van de critic; daarna is elke gridgrootte gratis. Zie §8.

---

## 7. Twee valkuilen

### 7.1 De inserter-oriëntatie — hier gaat het stil fout

In `g001` (`tasks.py:864`) volgt de oriëntatie van inserter en kist uit `d`,
de **drillrichting**. Zodra de keten afbuigt klopt dat niet meer: de inserter
moet uit de richting van de **laatste belt** volgen.

Zet dat verkeerd en de keten ziet er in de render correct uit, `place()`
accepteert alles, en de kist blijft leeg. Dat is precies het foutbeeld dat je
bij de agent gaat zoeken.

> **Verifieer per trede dat `ScriptedAgent` 1,0000 haalt** vóór er getraind
> wordt. Haalt het script het niet, dan is de task stuk en niet de agent
> (`.claude/rules/verification.md`).

### 7.2 Het aantal patronen vermenigvuldigt

Een convolutie is translatie-equivariant maar **niet rotatie-equivariant**,
dus elke windrichting is een eigen patroon. De hoek vermenigvuldigt daarmee:
4 richtingen × 3 offsets = 12 waar er nu 4 zijn.

Dat is relevant omdat op G.002 **twee van de drie seeds één richting
volledig lieten vallen** (F49) — 74,7 %, 100,0 % en 77,6 %, waarbij het per
seed verschilde wélke richting sneuvelde. De uitkomst per richting is bijna
binair, dus de score kan maar een handvol waarden aannemen en één gemiste
richting kost meteen een groot stuk.

Gevolgen voor de opzet:

- **Meerdere seeds per trede.** Eén seed is op deze ladder geen meting.
- **Klein beginnen en uitbouwen**, zoals in §6 — niet meteen alle hoeken.
- **Entropie als vroeg stopsignaal.** Zakt een seed onder ~0,1 terwijl hij
  nog ver van het plafond zit, dan is hij vast: seed 0 kreeg 2M extra steps
  en ging van 75,0 % naar 75,3 %.

**Canonicaliseren is géén oplossing** en staat hier bewust niet: seed 1
leerde alle vier de richtingen met exact dezelfde architectuur, dus de
capaciteit is er. Het is een lokaal optimum, geen representatietekort (F49).

---

## 8. Voor de verre toekomst

Buiten scope voor nu, hier genoteerd zodat het niet verdwijnt:

- **Obstakels** die een bocht afdwingen in plaats van hem alleen toe te staan
- **Verspringende opzet** zoals C.002, waar de geometrie per wereld verschilt
- **Grotere grids** (12×12 → 24×24) — toetst of de conv-kop meeschaalt zonder
  hertraining, de eigenschap waarvoor hij boven Linear gekozen is. Nog nooit
  gemeten, en het draagt de hele G- en H-ladder. **Vraagt eerst de
  critic-wijziging uit §6.4**: de actor is bordonafhankelijk, de critic niet.
  Volgorde: critic omzetten → hertrainen op 12×12 tot het oude niveau →
  pas dan opschalen, zodat het verschil toewijsbaar blijft
- **Meerdere ketens tegelijk** op één bord

De eerste drie zijn los van elkaar te meten en elk goedkoop.
