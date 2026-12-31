# Planner en policy — hoe de agent zijn einddoel leert kennen

**Status:** ontwerpvoorstel, niets van gebouwd. Geschreven 2026-08-11 naar
aanleiding van de vraag: als een LLM op eigen kracht veertien lagen diep in
de receptenboom komt en wij zonder LLM werken, waar halen wij die kennis dan
vandaan?

---

## Conclusie eerst

**De receptenboom hoort niet in het neurale net. Hij hoort in een planner
ernaast.** De boom is exact, volledig bekend en foutloos opzoekbaar — daar is
geen gradient descent voor nodig, en RL is het duurste gereedschap dat er is.

De scheiding die ik voorstel:

| | wie | leert het? |
|---|---|---|
| **Wát** er gemaakt moet worden en hoevéél | planner | nee — opzoeken en rekenen |
| **Wáár** het komt te staan en **hóe** je het bouwt | policy | ja |

Dat is dezelfde scheidslijn die Koen zelf trok: *het einddoel moet het kennen,
de HOE moet het zelf ontdekken.* Dit document werkt uit wat daar concreet
voor nodig is, en waar het misgaat.

---

## 1. Kennis versus vaardigheid

Alles in dit project valt in één van twee bakken, en die grens is scherper
dan hij lijkt.

**Kennis — opzoekbaar, exact, gratis.** Recepten (1 gear = 2 plates),
ratio's, machinegroottes, beltsnelheden, craft-tijden, welke technologie wat
vrijspeelt. Dit staat allemaal in `data.raw` en verandert nooit tijdens een
spel. Een dictionary weet het antwoord beter dan een netwerk het ooit zal
benaderen.

**Vaardigheid — geen gesloten oplossing, dus leren.** Waar leg je de belts
neer als er al iets staat. Hoe ga je om met een ertsveld dat opraakt. Wat doe
je als de doorvoer tegenvalt. Welke volgorde is handig als je niet alles
tegelijk kunt bouwen. Hier bestaat geen tabel die het antwoord geeft, en hier
verdient RL zijn prijs.

De regel die daaruit volgt: **als iets opzoekbaar is, zoek het op.** Het is
geen zwakte om kennis in te bouwen; het is de enige manier om de leercapaciteit
te besteden aan wat er echt te leren valt.

---

## 2. Wat de LLM-route gratis krijgt en wij niet

De vergelijking met de LLM-aanpak is niet oneerlijk maar wel leerzaam, en ze
wijst precies naar wat wij moeten bouwen.

Een LLM brengt zijn kennis mee uit zijn training: wat Factorio is, wat een
raket vraagt, hoe een base eruitziet, waarom je een furnace brandstof geeft.
Die kennis zit al in het model voordat het ook maar één zet doet — en je kunt
er tijdens het spelen nog mee praten en bijsturen.

Een RL-policy begint met ruis. Hij weet niet dat er een spel is, laat staan
een raket. En zodra hij draait kun je er niets meer tegen zeggen, precies
zoals Koen opmerkt: hij speelt met de wereld die voor hem ligt, en de enige
taal die hij verstaat is wat er in zijn observatie staat.

**Dus wat de LLM in taal meebrengt, moeten wij in de observatie en de planner
leggen.** Dat is geen omweg om een tekortkoming te verbergen — het is dezelfde
kennis, vertaald naar een vorm die geen taal spreekt.

En dat werkt aantoonbaar. Elke keer dat er kennis aan de observatie is
toegevoegd, sprong het resultaat:

| toevoeging | effect | bron |
|---|---|---|
| dynamisch masker (welke zetten zijn zinvol) | policies die slechter dan random plaatsten, verdwenen | F37 |
| doelkanaal (wélke kist het doel is) | de agent stopte met zoeken en passeerde het doel niet meer | F41 |
| richtingskanalen (waar ligt het doel) | 0,391 → 0,898 op 500 k, zelfde net, zelfde vlaggen | `2026-08-11-1542` vs `-1409` |

**Maar het is niet de enige as, en op H.001 was het niet eens de sterkste.**
Hier stond eerst dat de sprongen "telkens zonder één hyperparameter" kwamen.
Dat is onjuist en de metingen van 2026-08-11 weerleggen het. Vier koude
runs van 1M op H.001, zonder richtingskanalen, alleen hyperparameters:

| run | n_envs | ent_coef | resultaat |
|---|---|---|---|
| `2026-08-09-1941-H001-koud` | 512 | 0,01 | 0,4539 |
| `2026-08-11-0952-H001-koud-n128` | 128 | 0,01 | 0,6631 |
| `2026-08-11-1059-H001-ent03` | 128 | 0,03 | 0,8320 |
| `2026-08-11-1148-H001-ent10` | 128 | 0,10 | **0,9941** |

Van 7/12 naar 12/12 windrichtingen, +54 pp, zonder één kanaal toe te voegen.
(Eén nuance: tussen rij 2 en 3 zit ook `--budget 5`, run `1008`, goed voor
+5,7 pp — dat is een taakwijziging. De overige ~48 pp is hyperparameter.)

**De twee assen pakken verschillende problemen aan, en dát is het punt dat
overeind blijft.** Ze zijn niet uitwisselbaar:

- `ent_coef 0,10` loste een **exploratieprobleem** op. De per-patroon-logging
  liet zien dat bepaalde windrichtingen nooit gevonden werden — het plateau
  op 9/12 was geen onvermogen maar een gebrek aan variatie in wat er
  geprobeerd werd.
- De richtingskanalen losten een **informatieprobleem** op. Daar hielp geen
  entropy: de logit die de belt legt kan de kist domweg niet zien (gemeten:
  Δlogit exact 0,000 zodra de kist buiten bereik 3 ligt, §7).

Welke van de twee bindt, hangt dus van de taak af — en dat is precies waarom
een verkeerde diagnose duur is. Wat de intuïtie "geef mee wat je kunt
meegeven" ondersteunt, is de eerste tabel. Wat ze niet ondersteunt, is de
gedachte dat hyperparameters er niet toe doen.

---

## 3. De architectuur: drie lagen, niet twee

```
   ┌──────────────────────────────────────────────┐
   │ 1. KENNISBASIS      (statisch, uit data.raw) │
   │    recepten, ratio's, groottes, techtree     │
   └────────────────────┬─────────────────────────┘
                        │  feiten, geen redenering
   ┌────────────────────▼─────────────────────────┐
   │ 2. PLANNER          (deterministisch)        │
   │    backward chaining vanaf "1 raket"         │
   │    + rate-berekening → subdoelen             │
   └────────┬───────────────────────▲─────────────┘
            │ één subdoel            │ gelukt / niet / halve doorvoer
   ┌────────▼───────────────────────┴─────────────┐
   │ 3. POLICY           (leert, PPO)             │
   │    bouwt dit subdoel in de ruimte            │
   └──────────────────────────────────────────────┘
```

**De planner is een compiler, geen agent.** Hij redeneert niet onder
onzekerheid en hij leert niets. Hij neemt een doel en zet het om in een
geordende lijst opdrachten. Backward chaining vanaf het einddoel — precies de
"reverse knowledge" die Koen eerder in Factorio zelf heeft toegepast — werkt
hier omdat de receptenboom een DAG is met exacte ratio's.

**De policy weet niet dat er een raket bestaat.** Hij ziet één opdracht:
*maak hier X van Y, met deze doorvoer.* Dat is precies waarom hij
overdraagbaar is tussen alle knopen van de boom: elke knoop is dezelfde soort
opgave.

---

## 4. De interface — en waarom die er al bijna is

Dit is het deel dat het meest concreet is, want het ligt al grotendeels klaar.

Een subdoel is:

```
(bron_item, doel_item, rate, gebied)
```

> *"Maak PLATE uit ORE, 1,5 per seconde, binnen dit gebied."*

Vergelijk dat met wat de huidige taken al doen. `Task` heeft een
`target_item`; `env.observe()` heeft een doelkanaal (`k_doel`) dat aanwijst
wáár het naartoe moet, en item-kanalen voor elk itemtype. **I.002 is al
letterlijk één knoop van de receptenboom**: drill → furnace → kist ís
`iron ore → iron plate`. Wat er nu ontbreekt is niet de infrastructuur maar
drie dingen:

1. **Het bron-item als kanaal**, zodat de policy weet wat er binnenkomt en
   niet alleen wat eruit moet.
2. **Een rate-signaal**: "1,5/s" in plaats van "zo veel mogelijk". Nu is meer
   altijd beter; straks moet hij weten wanneer het genoeg is, anders bouwt
   hij twintig drills waar er drie nodig zijn.
3. **Een gebied**: het stuk kaart waarbinnen hij mag bouwen. Nu is dat het
   hele bord.

Alle drie zijn observatiekanalen, geen nieuwe architectuur. Dat is de goede
soort uitbreiding: hij breekt geen checkpoints (`migreer_naar_nu()` zet een
nieuw kanaal op nul) en hij verandert niets aan de policy zelf.

---

## 5. De terugkoppeling — hier zit het echte risico

De pijl terug omhoog in het schema is het moeilijkste deel van dit ontwerp, en
het is de reden dat dit een lus is en geen pijplijn.

De planner rekent uit: *twaalf assemblers voor gears.* Hij weet niet of ze
passen, of het ertsveld het levert, of de belt verzadigt, of er nog ruimte is
nadat de vorige keten is gelegd. Alleen de policy komt daarachter, en dan pas
tijdens het bouwen.

Dus moet de policy terug kunnen melden:

- **gelukt** — subdoel af, gemeten doorvoer X
- **gelukt maar te traag** — 0,8/s waar 1,5/s gevraagd was
- **niet gelukt** — geen ruimte, of de route is geblokkeerd

en de planner moet daarop kunnen herplannen: ander gebied, meer parallel,
andere volgorde. **Dat is de bouwsteen die nergens in dit project bestaat en
die ook niet uit de receptenboom komt.** Wie hier optimistisch over is,
onderschat het.

---

## 6. Wat dit ontwerp níét oplost

Eerlijk zijn over de gaten is belangrijker dan het plaatje afmaken.

- **Gebiedsindeling (floorplanning).** Wie bepaalt wáár de smeltoven-sectie
  komt en waar de gears? Dat komt niet uit de boom en het is geen keten-taak.
  Het is een derde probleem, en mogelijk het moeilijkste van de drie.
- **Alles wat geen keten is.** Onderzoek, stroom, fluids, erts zoeken,
  uitbreiden, biters. De boom zegt daar niets over. Voor elk daarvan komt de
  vraag opnieuw: planner of policy?
- **De tijdshorizon.** Een raket is uren speeltijd. De policy werkt op
  seconden. Die kloof overbrug je met hiërarchie, en hiërarchisch RL is een
  onderzoeksgebied, geen implementatiedetail.
- **Onderzoek verandert wát mogelijk is.** De boom is niet statisch tijdens
  een spel: technologieën spelen recepten vrij. De planner moet dus plannen
  over een boom die groeit. Dat is oplosbaar (het is nog steeds een DAG) maar
  het is geen backward chaining meer alleen.

---

## 7. Realiteitscheck: drie dagen voor belts

De zorg is terecht en verdient een eerlijk antwoord, niet een geruststelling.

**Wat die dagen echt gekost heeft, was niet "belts werkend krijgen".** De
simulator werkte in sessie 1–2 en `scripts/demo.py` levert al sinds dag één
zijn platen. De tijd ging naar diagnose en meetgereedschap:

- het masker liet zetten toe die de wereld kapotmaakten (F37)
- alle conclusies bleken op runs te rusten die 20× te kort waren (F45)
- de baseline werd drie keer gemeten zonder de vlaggen van de run zelf
- een inserter die de verkeerde kant op stond kostte bijna een dag
- vandaag: de conv-head kijkt drie tegels ver op een bord van twaalf

Dat is infrastructuur, en die is grotendeels eenmalig. Elk van die fouten
faalde **stil** — dat is wat RL duur maakt, niet de belts.

**Maar de zorg klopt ook, op een andere manier dan hij gesteld is.** I.001 is
één keten van 4 tot 19 belts. Die haalt 0,98 na 3M steps warm gestart — en
alléén mét het richtingskanaal; zonder blijft hij op 0,39 steken. Trek je dat
lineair door naar een raket, dan is het hopeloos.

**Wat wél opvalt is dat langer trainen sterk afnemend rendement had.** Binnen
één koude keten op H.001 (`n_envs 512`, `ent_coef 0,01`, alles verder gelijk):
1M → 0,4539, 4M → 0,6479, 6M → 0,6926. Zes keer zoveel rekentijd voor +24 pp,
en de laatste 2M leverden nog +4,5 pp. Dat is geen weg naar 0,99.

Waar de grote sprongen wél vandaan kwamen was een betere diagnose: soms een
observatiekanaal (§2, eerste tabel), soms een hyperparameter die een
exploratieprobleem opende (§2, tweede tabel). Niet van geduld.

(De verleiding is om daar "en ent_coef 0,10 haalde 0,9941 op 1M" naast te
zetten. Dat zou vier variabelen tegelijk vergelijken — `n_envs`, `ent_coef`,
`budget` én steps — en precies de fout maken waar `.claude/rules/` regels
tegen heeft.)

Dit ontwerp trekt de kennis-as door naar het einddoel. Dat is een keuze, geen
gevolgtrekking uit de metingen: het argument ervoor is dat de receptenboom
exact bekend is, niet dat de andere as niet werkt.

Wat dit **niet** garandeert:

- dat de sprong er ook is als de opgaven groter worden — dat is de aanname
  waar het hele project op rust, en ze is niet getoetst voorbij één keten;
- dat de hyperparameter-as niet meeschaalt. Mijn verwachting is van niet
  (entropy bonus is ongerichte exploratie, en die schaalt slecht met de
  omvang van de zoekruimte) — maar dat is een **hypothese**, en na de
  correctie hierboven is dat precies het soort claim waar terughoudendheid
  op zijn plaats is.

---

## 8. De eerste toets — meetbaar, en nu al mogelijk

Niet de 1.1-boom bouwen. Het mechanisme bewijzen op de boom die er al ligt:

```
ORE ──(furnace, 1:1)──► PLATE ──(assembler, 2:1)──► GEAR
```

Dat staat in `Config.furnace_recipe` en `Config.assembler_recipe`
(`sim.py:82`) en is een boom van drie lagen. De toets:

> **Kan een planner uit het doel "ik wil GEAR" zelf afleiden dat er een
> drill → furnace → assembler-keten nodig is, en daar de subdoelen van maken
> die wij nu met de hand in `tasks.py` schrijven?**

Dat is te toetsen zonder één trainingsrun: de gegenereerde subdoelen moeten
overeenkomen met wat `i001()` en `i002()` nu handmatig opzetten. Groen of
rood, in een pytest.

Lukt het, dan genereert de planner het curriculum in plaats van wij, en is de
brug naar de raket aangetoond op een schaal waar alles meetbaar is — dat
raakt SC4 rechtstreeks. Lukt het niet, dan weten we dat nu en niet na fase 4.

Kosten: een dag, geen GPU. Dat is "meet eerst, bouw daarna" toegepast op de
grootste openstaande aanname van het project.

---

## Open vragen om aan `decisions.md` toe te voegen

- **Q13 — Waar komt de gebiedsindeling vandaan?** Planner, policy, of een
  derde component? Dit is het gat dat §6 openlaat en het blokkeert alles
  voorbij één keten per gebied.
- **Q14 — Wat is het foutcontract tussen planner en policy?** Zonder
  afgesproken faalmeldingen kan de planner niet herplannen, en dan is de
  koppeling eenrichtingsverkeer.
- **Q15 — Krijgt de policy een rate-doel of blijft "meer is beter"?** Dit
  raakt de reward-functie en is dus een experiment (§`.claude/commands/experiment.md`),
  geen implementatiekeuze.

---

*Zie ook: [`ROADMAP.md`](ROADMAP.md) §Fase 6 (waar dit als los idee stond),
[`FACTORIO-DATA.md`](FACTORIO-DATA.md) (waar de kennisbasis vandaan komt),
[`FINDINGS.md`](FINDINGS.md) (de metingen achter §2 en §7).*
