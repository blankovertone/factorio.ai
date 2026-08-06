# Roadmap

**Bron voor:** fasering en volgorde. Taken op dagniveau staan in
[`.context/todo.md`](../.context/todo.md); die verwijst hiernaar.

**Einddoel (DEC-06):** een neuraal netwerk dat Factorio 1.1 speelt en
uitspeelt met een **raketlancering**.

Het principe door de hele roadmap heen: **elke fase eindigt in een meting,
niet in code.** Een fase is af als er een getal in
[`FINDINGS.md`](FINDINGS.md) staat dat aantoont dat het werkt.

---

## De afstand tot het doel, eerlijk benoemd

Wat er nu staat: 3 items, 6 entiteitstypes, 12×12 tegels, één keten van
drill naar chest.

Wat een raket vraagt in Factorio 1.1: ~14 lagen diepe recepten, olie- en
fluidverwerking, stroomopwekking en -distributie, onderzoek (labs +
science packs), bouwkosten en inventaris, een kaart van duizenden tegels,
en biters. Dat is niet een groter grid — dat zijn andere problemen.

Daarom is de opbouw hieronder niet "steeds meer van hetzelfde", maar een
reeks waarin elke fase één nieuwe klasse van probleem toevoegt en meet of
het geleerde meegaat. De brug tussen fase 2 en het echte spel is het
risicovolste deel van het project; die staat expliciet als eigen fase.

---

## Fase 0 — Simulator + environment ✅

Gevectoriseerde simulator, batched env-wrapper, curriculum, ASCII-render,
benchmark, testsuite. Afgesloten met F1 t/m F4 in
[`FINDINGS.md`](FINDINGS.md).

---

## Fase 1 — Eerste PPO op de eerste trede 🔄

**Doel:** één policy die B.001 aantoonbaar beter doet dan de random vloer.
Dit is de vraag "leert het systeem überhaupt van startpositie naar
eindpositie" — niets meer.

> **Bijgesteld 2026-08-06.** Gehaald op B.001 (F5.1), maar F11 liet zien dat
> het een gememoriseerde coördinaat is: met het gat elders scoort dezelfde
> policy nul. Fase 1 is daarmee pas echt af als **B.002** gehaald wordt — de
> trede waar het gat per episode verspringt. Zie
> [`CURRICULUM.md`](CURRICULUM.md).

1. **Trainingsomgeving op de 5080-PC.** Repo clonen, torch met CUDA,
   `python -m pytest` groen, `bench.py` opnieuw draaien (F2/F6 zijn
   laptop-cijfers).
2. **PPO opzetten.** CleanRL's `ppo.py` als basis — obs is al
   `(N, C, H, W)`. Kleine CNN, twee conv-lagen is genoeg voor 12×12. Geen
   `SubprocVecEnv`: de env is al batched, de rollout-buffer indexeert direct.
3. **Eerste run op B.001.** Succescriterium: `frac_nonzero` structureel boven
   de random baseline, over minstens 3 seeds.
4. **Experiment-hygiëne.** Config + seed + commit-hash + resultaat per run
   naar `experiments/`. Zie `.claude/skills/rl-experiment/SKILL.md`.

**Meetbudget:** ~32 min per 1M env-steps op de laptop (F6), sneller op de
5080-PC. Een run van 2–5M env-steps is dus 1–3 uur.

**Succescriterium:** SC1.

---

## Fase 2 — Curriculum met transfer ⏳

**Doel:** de basisladder aflopen, elke trede met warm start van de vorige.
Hier wordt de kernaanname van het hele project getoetst: **draagt geleerd
gedrag over naar een moeilijkere taak?** Zo niet, dan werkt de route naar
een raket via curriculum niet en moeten we die aanname vroeg vervangen.

1. **Gefactoriseerde actie-head.** Aparte heads voor cel / type / richting
   in plaats van één softmax over 2162 acties. Noodzakelijk om later
   grid-groottes te kunnen variëren zonder de policy weg te gooien — en
   het is meteen wat een checkpoint van 76 MB naar iets hanteerbaars brengt:
   die ene `Linear` is 19,9M van de parameters.
2. **Transfer-mechaniek.** Encoder los opslaan van de action-head, zodat
   een veranderende actieruimte de encoder niet ongeldig maakt.
3. **Meten dát transfer werkt.** Een trede vanaf de vorige versus dezelfde
   trede from scratch, zelfde seeds. Levert transfer niets op, dan is dat
   het belangrijkste resultaat van het project tot dan toe — en wil je het
   vroeg op de ladder weten, niet bovenaan.
4. **Ladder-runner** die de tredes achter elkaar draait en per trede logt.

Welke tredes er zijn: [`CURRICULUM.md`](CURRICULUM.md), niet hier.

**Succescriterium:** SC2 en SC4.

---

## Fase 3 — Validatie tegen het echte spel ⏳

**Doel:** een geleerde layout die in het echte Factorio 1.1 daadwerkelijk
produceert. Dit is de eerste keer dat het project het spel raakt, en de
lus die alle versimpelingen toetst.

1. **Blueprint-export.** Layout → JSON → zlib deflate → base64 met prefix
   `0`. Plakken in het spel, doorvoer meten.
2. **Grootte-mapping.** Machines zijn hier 1×1 en in het spel 2×2/3×3. De
   export moet daarop mappen of de sim moet echte groottes krijgen — dit
   is de eerste versimpeling die pijn gaat doen.
3. **Verschil meten.** Doorvoer in de sim vs in het spel, per layout. Elk
   significant verschil is een kandidaat om een versimpeling op te heffen
   (zie `ARCHITECTURE.md` §6) — en alleen dán.

**Succescriterium:** SC3.

---

## Fase 4 — Realisme: van speelgoed naar Factorio 1.1 ⏳

**Doel:** de simulator laat zien wat het spel laat zien. Zonder deze fase
leert een agent iets over factosim, niet over Factorio.

1. **Echte constanten.** `data.raw` uit 1.1 via `--dump-data`:
   beltsnelheid per tier, inserter swing times, mining speed, recepttijden.
   Zie [`FACTORIO-DATA.md`](FACTORIO-DATA.md).
2. **Echte groottes en belts.** Machines 2×2/3×3, belt met 8 items in twee
   lanes. Beide raken de kern van `sim.py`.
3. **De receptenboom.** Van 3 items naar de volledige 1.1-boom, of in elk
   geval het pad naar de raket. Dit is de grootste inhoudelijke uitbreiding
   van het project.
4. **Nieuwe mechanieken**, in deze volgorde van noodzaak voor een raket:
   stroom → fluids/olie → onderzoek en science packs → bouwkosten en
   inventaris. Elk daarvan is een eigen curriculum-stap waard.
5. **Herschrijven voor snelheid.** Rust (pyo3 + rayon) of numba — hier
   wordt het onvermijdelijk, want de sim is dan de bottleneck naast een
   5080. `sim.py` blijft de referentie: de snelle versie moet er tick voor
   tick identiek uitkomen op een testsuite van layouts (DEC-03).
6. **Grotere grids.** 12×12 → 64×64 en groter, met de gefactoriseerde head.

---

## Fase 5 — Het echte spel spelen ⏳

**Doel:** de agent bouwt in Factorio 1.1 zelf, niet in een simulator.

1. **Interface.** Lua-mod + RCON op een headless server is de kansrijkste
   route: volledige toegang tot de spelstaat en acties, zonder pixels.
2. **Observatie.** Een uitgelezen kaart in dezelfde `(C, H, W)`-vorm als
   factosim, zodat een policy uit fase 2/4 er überhaupt op past. Vision
   (pixels) is een andere, veel duurdere route — alleen als de mod-route
   niet kan.
3. **Sim-to-real meten.** Hoeveel van wat in factosim geleerd is, werkt
   direct in het spel? Dat getal bepaalt of factosim voortraining is of
   alleen een leerschool voor ons.

---

## Fase 6 — De raket 💡

**Doel:** SC5 — een raket gelanceerd in Factorio 1.1 door de agent.

Dit is geen "grotere versie van fase 5". Het vraagt planning over een
horizon van uren speeltijd, doelen die de agent zelf moet opdelen, en
omgaan met onderzoek dat pas later nieuwe mogelijkheden vrijspeelt. De
concrete aanpak is nu nog niet te bepalen — die volgt uit wat fase 2 over
transfer laat zien en wat fase 5 over sim-to-real laat zien.

Ideeën om te bewaren, niet om nu op te acteren: hiërarchische policies
(een planner die subdoelen kiest, een bouwer die ze uitvoert), doelen uit
de techtree afleiden in plaats van handmatig curriculum, imitatie van
menselijke blueprints als startpunt.

---

## Na v1: Factorio 2.0 / Space Age 💡

2.0 en 2.1 hebben andere productsamenstellingen maar dezelfde
kernmechanica (DEC-07). Ruimteschepen en andere planeten komen erbij. Dat
is v2 — pas relevant als de raket in 1.1 gelukt is.

---

## Wat we bewust NIET doen

| Niet | Waarom |
|---|---|
| Direct trainen op de bovenste trede | reward is nul, gradient is nul — F3 |
| Nu al Rust/numba | logica staat nog niet vast (DEC-03); doorvoer is nu geen knelpunt (DEC-08) |
| Nu al echte constanten | verandert niets aan of het leert |
| Nu al vision/pixels | de mod-route geeft dezelfde info voor een fractie van de kosten |
| Nu al 2.0 / Space Age | v1 is 1.1 met een raket (DEC-07) |
| Meerdere wijzigingen per experiment | dan meet je niets |

---

*Last Updated: 2026-08-05*
