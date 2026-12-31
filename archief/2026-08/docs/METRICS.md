# Metrieken & begrippen — hoe lees je een trainingsrun

Uitlegdocument, geen meetdocument. De cijfers hieronder zijn illustraties;
actuele resultaten staan in [`FINDINGS.md`](FINDINGS.md) en in de runmappen
onder `experiments/runs/`.

Bedoeld om er later op terug te vallen: wat betekent elk getal dat langskomt,
en wanneer is een getal goed nieuws.

---

## 1. Wat er per beurt gebeurt

De lus die alles aandrijft, in één alinea. De agent kijkt naar het grid,
kiest één actie, de simulator draait een stukje door, en er komt een
beloning uit. Dat herhaalt tot de episode voorbij is.

| Begrip | Wat het is |
|---|---|
| **Tick** | Eén simulatiestap in de spelwereld. Een belt beweegt elke `belt_period` ticks, een furnace smelt in `furnace_ticks` ticks. |
| **env-steps** | Eén beurt van de agent: één actie, daarna `ticks_per_step` (40) ticks simuleren. Niet hetzelfde als een tick. |
| **Episode** | Eén volledig potje: `build_steps` beurten (6 op B.001), daarna nog `settle_ticks` (600) ticks uitloop zodat wat er staat ook kan produceren. Dan tellen wat er in de kist ligt en opnieuw beginnen. |
| **Environment (env)** | Eén spelwereld. Er draaien er honderden tegelijk (`n_envs`), niet als processen maar als extra dimensie op elke array — zie [`ARCHITECTURE.md`](ARCHITECTURE.md). |
| **Actie** | Eén keuze uit: niets doen, klaar zeggen, of één entiteit plaatsen. Drill, belt en inserter hebben een richting; furnace, assembler en chest niet. Op 12×12 zijn dat **2162 opties per beurt**. Was 3457 tot 2026-08-06 — zie [`SPELREGELS.md`](SPELREGELS.md) N14. |
| **Reward** | Wat de agent per beurt aan punten krijgt: +1 per nieuw item in de kist, eenmalig +`first_item_bonus` (5,0) bij het állereerste item, −`illegal_penalty` (0,05) voor een plaatsing die niet mag. |
| **Policy** | Het netwerk dat van "grid" naar "actie" gaat. Synoniem: de agent. |
| **Observatie (obs)** | Wat de policy ziet: een stapel van 18 kaartlagen van 12×12 — één laag per entiteitstype, vier voor richtingen, erts, items, machinebuffers, en het beurtnummer. Geen pixels. |

---

## 2. De twee meetlatten

Een score op zichzelf zegt niets. Elke run meet daarom eerst zijn eigen
vloer en plafond, met exact dezelfde evaluatiefunctie als de policy
(`ppo.py:237`) — anders vergelijk je twee getallen die niet vergelijkbaar
zijn.

- **Random baseline (de vloer).** Een agent die volstrekt willekeurig uit
  de 2162 acties kiest. Alles wat hier structureel bovenuit komt, is
  geleerd en geen toeval. Op B.001 en B.002 scoort random rond een half procent; op tasks waar de hele keten ontbreekt
  scoort hij nul, en dát is de reden dat de ladder onderaan begint —
  zonder variatie in de beloning is er niets om uit te leren (F3).
- **Scripted (het plafond).** Een handgeschreven programmaatje dat de
  oplossing gewoon wéét (`agents/scripted.py`). Zo goed kan het maximaal
  worden. Komt de policy hier in de buurt, dan is de task op.

Een resultaat tussen vloer en plafond is leren. Eronder is falen. Een
getal zonder deze twee ernaast is geen resultaat.

---

## 3. De twee scorecijfers

Dit zijn de cijfers waarop een run beoordeeld wordt.

### `frac_nonzero` — het belangrijkste getal

Het aandeel van de parallelle werelden waarin **überhaupt iets**
geproduceerd is aan het eind van de episode. 0,00195 betekent: in ongeveer
1 op de 512 werelden lukt het. 1,000 betekent: in allemaal.

Waarom dit belangrijker is dan de beloning zelf: op deze tasks is de
beloning meestal nul, en een gemiddelde van veel nullen met af en toe een
uitschieter is een misleidend getal. `frac_nonzero` onderscheidt "het lukt
soms per ongeluk" van "het lukt structureel", en dat is precies de vraag
van fase 1.

### `mean_produced`

Hoeveel items er gemiddeld in de kist liggen aan het eind. Zegt iets over
kwaliteit zodra `frac_nonzero` op 1 zit: bouwt hij de lijn snel of pas in
de laatste beurt? Zolang `frac_nonzero` laag is, is dit cijfer ruis.

---

## 4. De kolommen in `metrics.csv`

Eén regel per **iteratie**: één ronde van "ervaring verzamelen, dan het
netwerk bijwerken". Deze cijfers gaan niet over hoe goed de agent is, maar
over hoe gezond het leerproces verloopt.

| Kolom | Betekenis | Wat je wil zien |
|---|---|---|
| `iteration` | Rondenummer. | — |
| `global_step` | Hoeveel env-steps er in totaal verwerkt zijn. De x-as van elke grafiek. | — |
| `mean_reward` | Totale beloning over een hele episode, gemiddeld over alle werelden (`ppo.py:139`). Bevat de bonus en de boetes, dus **niet** gelijk aan `mean_produced`. | Omhoog, en het verschil met `mean_produced` moet verklaarbaar zijn. |
| `frac_nonzero` | Zie §3. | Omhoog richting het scripted-plafond. |
| `entropy` | Hoe verdeeld de policy nog is over zijn opties. Start hoog (bijna uniform over 2162 acties ≈ 7,7), zakt naarmate hij overtuigd raakt. | Geleidelijk omlaag. Te snel naar nul = hij heeft zich vastgebeten in één gewoonte vóór hij iets goeds gevonden had. Blijft plat hoog = hij leert niets. |
| `illegal_rate` | Aandeel beurten waarin hij iets probeert te plaatsen wat niet mag (bezette tegel, buiten het grid). De vroege waarschuwing dat de plaatsingsregels niet oppikken. | Omlaag. Loopt hij op terwijl de score stijgt, dan is de boete te licht: hij heeft geleerd dat de overige beurten er niet toe doen. Onschadelijk zolang één zet volstaat, een probleem zodra alle beurten nodig zijn. |
| `illegal_rate` — **noemer** | Alleen over de werelden die in die beurt nog **mochten** plaatsen. Wie klaar heeft gezegd, doet niets meer en kan dus ook niets fout doen; zonder deze correctie zakt `illegal_rate` doordat de policy stopt in plaats van doordat hij beter plaatst, en meet je `klaar_rate` een tweede keer. Gewijzigd 2026-08-07 — cijfers van vóór die datum zijn over álle werelden gemiddeld. |
| `entropy` — **als leersignaal** | Hoe onbeslist de policy is. Maximaal is `ln(palette)`: 6,36 bij 576 acties. | **De betrouwbaarste indicator dat er iets te leren valt** (2026-08-08). Op B.001–B.003 zakte hij naar 2,4–3,1 zodra er een gradiënt was; op B.005 zonder werkende beloning bleef hij op 5,2. Stijgt `frac_nonzero` terwijl de entropie hoog blijft, dan is dat verdacht — waarschijnlijk ruis of gratis werelden, geen kunde. |
| `klaar_rate` | Aandeel werelden waarin hij ooit **klaar** zegt. | Zonder `klaar_bonus` staat dit op 0,000 en dat is rationeel: klaar zeggen levert niets op en sluit latere zetten uit (F24). Met bonus is dit dé metriek van dat experiment. |
| `klaar_beurt` | In welke beurt hij gemiddeld klaar zei, over de werelden die het zeiden. `nan` als niemand het zei. | Richting **`min_zetten` + 1** — dat is de vroegst mogelijke beurt en levert de volle bonus. Op B.001 t/m B.003 is dat 2, op B.004 (twee zetten) is dat **3**. Zakt hij eronder, dan stopt hij vóór de keten af is; dat levert niets op maar wijst op een verkeerd geleerde gewoonte. |
| `policy_loss` | Interne rekengrootheid van de actor. Op zichzelf niet interpreteerbaar — schommelt rond nul. | Geen NaN, geen explosie. |
| `value_loss` | Hoe ver de criticus ernaast zit (zie hieronder). | Omlaag. |
| `explained_var` | **Hoe goed de criticus is.** 1,0 = perfecte voorspelling, 0 = net zo goed als altijd het gemiddelde gokken, negatief = slechter dan dat. | Boven 0, liefst richting 1. Sterk negatief betekent dat de criticus de weg kwijt is en de actor het zonder bruikbare hulp doet. |
| `approx_kl` | Hoe ver de policy in deze ronde van zichzelf is afgeweken. PPO mag per ronde maar een beetje veranderen; te grote sprongen maken het instabiel. | Klein en stabiel (grofweg < 0,05). |
| `clipfrac` | Hoe vaak PPO's rem is ingegrepen om zo'n te grote stap af te knijpen. | Laag. Structureel hoog = de leersnelheid staat te hoog. |
| `lr` | Leersnelheid. Wordt bewust afgebouwd naar bijna nul aan het eind, zodat de policy tot rust komt. | Nette aflopende lijn. |
| `early_stop_kl` | 1 als de ronde vroegtijdig is afgebroken omdat `approx_kl` te ver opliep. | Meestal 0. |

### Actor en criticus, kort

PPO traint twee dingen tegelijk in één netwerk:

- de **actor** kiest de zetten;
- de **criticus** (value head) voorspelt "vanuit deze situatie verwacht ik
  ongeveer zoveel punten te halen".

Die voorspelling is er niet voor de sier: het verschil tussen "wat ik
verwachtte" en "wat er werkelijk gebeurde" bepaalt of een zet als goed of
slecht wordt geboekt (het **advantage**). Deugt de criticus niet, dan valt
die correctie weg en leert de actor van rauwe uitkomsten. Op een task met
één grote, directe beloning kan dat nog net; zodra beloningen schaars of
laat zijn, breekt het.

`explained_var` is dus geen bijzaak — het is de gezondheidsmeter van de
halve helft van het algoritme.

---

## 5. Wat er in een runmap staat

```
experiments/runs/2026-08-05-t1_gap/
├── config.json          alle hyperparameters + commit-hash + baselines + eindresultaat
├── README.md            hypothese / opzet / uitkomst / conclusie (handmatig invullen)
└── seed0/
    ├── metrics.csv      logboek: één regel per iteratie (§4)
    └── checkpoint.pt    de geleerde gewichten van het netwerk
```

`metrics.csv` en `checkpoint.pt` zijn **twee losse dingen**, niet een
samenvatting van elkaar. De csv is het verslag van hoe het leren verliep;
de checkpoint is het brein zelf, waarmee je de policy opnieuw kunt laten
spelen. Uit het een volgt het ander niet.

`config.json` bevat de commit-hash (`train.py:38`) — zonder anker in de
geschiedenis is een run over drie weken niet te reproduceren (DEC-09).

---

## 6. De grafiek

```powershell
python scripts/plot_run.py experiments/runs/2026-08-05-t1_gap
```

Zet `metrics.csv` om in een PNG (`curves.png`) in dezelfde map, met zes
panelen: `frac_nonzero`, `mean_reward`, `entropy`, `illegal_rate`,
`explained_var` en `value_loss`. Meerdere seeds komen als aparte lijnen in
hetzelfde paneel. Rechtsboven in elk paneel staat welke kant op goed is.

### De drie hulplijnen in het frac_nonzero-paneel

| Lijn | Wat het is |
|---|---|
| `random (vloer)` — streepjes | wat willekeurig bouwen haalt. Eronder blijven = niets geleerd. |
| `aantoonbaar boven toeval` — stippen | de statistische leerdrempel (zie hieronder). Hier begint "geleerd". |
| `scripted (plafond)` — streepjes | wat een oplosser die het antwoord wéét haalt. Hier eindigt de task. |

**De leerdrempel is berekend, niet gekozen.** De random-vloer is een
fractie *p*, gemeten over *N* werelden; de ruis daarop is
`sqrt(p·(1−p)/N)`. De drempel ligt drie keer die ruis boven de vloer — een
curve die daar structureel boven zit, kan niet meer aan toeval liggen. Is
de vloer nul, dan geldt `1/N` als ondergrens: één scorende wereld
is daar al meer dan toeval.

Voorbeeld: vloer 0,0020 met 256 werelden geeft een drempel van 0,0102.

### Het leermoment

De verticale stippellijn markeert de env-steps vanaf waar de curve de
drempel haalt **en niet meer terugvalt** — niet de eerste toevallige piek.
Die lijn wordt in álle zes panelen getekend, zodat je kunt zien wat
`entropy`, `illegal_rate` en de criticus deden op het moment dat het
kwartje viel. Blijft de run onder de drempel, dan staat er
`leerdrempel niet gehaald` en is er niets te concluderen.

### Waar je naar kijkt, in volgorde

1. **Haalt `frac_nonzero` de drempel, en hoe dicht komt hij bij het
   plafond?** Dat is het antwoord op de vraag.
2. **Waar zit het leermoment?** Een vlakke start gevolgd door een steile
   stijging is het normale patroon: hij vindt de zet een paar keer
   toevallig en het algoritme grijpt dat vast. Blijft de lijn plat, dan is
   er geen signaal om uit te leren en helpt geen enkele hyperparameter (F3).
   Verschuift het leermoment tussen twee experimenten, dan is dat het
   directe effect van de wijziging op de leersnelheid.
3. **Liggen de seeds op elkaar?** Drie lijnen die hetzelfde doen is een
   resultaat. Eén lijn is een anekdote, en drie lijnen die uiteenlopen is
   ook informatie — dan is het leren instabiel, niet onmogelijk.
4. **`explained_var` en `illegal_rate`** — de twee plekken waar het stil
   misgaat terwijl de score er goed uitziet.

### Wat de grafiek níét kan zeggen

Of het geleerde iets betekent. Alle curriculumtaken hebben één vaste
layout, dus een perfecte curve is ook verenigbaar met "één coördinaat
gememoriseerd". Zie [`CURRICULUM.md`](CURRICULUM.md) §Wat het curriculum
nu niet test en Q9 in `.context/decisions.md`.

---

## 7. Woordenlijst

| Term | In één zin |
|---|---|
| **PPO** | Proximal Policy Optimization — het leeralgoritme. Verzamelt ervaring, past de policy een klein beetje aan, herhaalt. Het "klein beetje" is het hele idee: grote sprongen maken RL instabiel. |
| **Seed** | Startnummer voor alle toevalsgetallen. Zelfde seed = zelfde run. Minstens 3 per experiment, want één seed is een anekdote. |
| **Rollout** | De ervaring die in één iteratie verzameld wordt vóór het netwerk wordt bijgewerkt. |
| **Minibatch / update-epochs** | Die verzamelde ervaring wordt in stukjes en meerdere keren doorgerekend, i.p.v. één keer in zijn geheel. |
| **Gamma (γ)** | Hoe zwaar toekomstige beloning meetelt t.o.v. directe. 0,99 = bijna even zwaar. |
| **Entropy bonus (`ent_coef`)** | Extra beloning voor onbeslistheid, om te voorkomen dat de agent zich te vroeg vastbijt. |
| **Greedy vs sampled** | Bij evaluatie: altijd de best geachte zet (greedy) of trekken uit de kansverdeling (sampled). Greedy is meestal iets beter en laat zien wat de agent écht denkt. |
| **Warm start / transfer** | Beginnen met de gewichten van een eerdere task in plaats van vanaf nul. De kernaanname van het curriculum, wordt in fase 2 gemeten en niet aangenomen (DEC-01). |
| **Checkpoint** | Opgeslagen netwerkgewichten (`checkpoint.pt`). |
| **Smoke-run** | Korte run (1 seed, weinig stappen) om te zien dat de machinerie draait. Levert **nooit** een leerclaim op. |

---

*Zie ook: [`FINDINGS.md`](FINDINGS.md) voor de gemeten cijfers,
[`ARCHITECTURE.md`](ARCHITECTURE.md) voor de simulator,
`.claude/skills/rl-experiment/SKILL.md` voor de experimentprocedure.*
