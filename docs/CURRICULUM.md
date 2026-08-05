# Curriculum — de ladder van leersessies

**Bron voor:** wat elke leertaak vraagt, langs welke assen het moeilijker
wordt, en hoe ver we op de ladder staan. De taken zelf staan in
[`factosim/tasks.py`](../factosim/tasks.py) — dat is de code-bron; dit
document legt de bedoeling en de stand vast.

Fasering op projectniveau: [`ROADMAP.md`](ROADMAP.md). Meetresultaten:
[`FINDINGS.md`](FINDINGS.md). Begrippen: [`METRICS.md`](METRICS.md).

---

## Stand van de ladder

Bijwerken na elke afgeronde run. Eén regel per taak; "beste resultaat" is
`frac_nonzero` over minstens 3 seeds, met de runmap erbij.

| Taak | Status | Beste resultaat | Run |
|---|---|---|---|
| t1_gap | ✅ gehaald | **1,000 ± 0,000** (3 seeds) · 52 items vs 26 scripted | `2026-08-05-t1_gap` |
| t2_belt | ⏳ | — | — |
| t3_smelt | ⏳ | — | — |
| t4_scratch | ⏳ | — | — |

Legenda: ✅ gehaald (≥3 seeds, boven de vloer) · 🔄 bezig · ⏳ nog niet
gestart · ❌ gefaald met een conclusie.

---

## De vier taken

Elke taak bouwt een deel van de keten voor en laat de agent de rest
afmaken. De doelketens staan in
[`factosim/agents/scripted.py`](../factosim/agents/scripted.py) — dezelfde
layout die de scripted bovengrens bouwt.

### t1_gap — één ontbrekende tegel

| | |
|---|---|
| **Voorgebouwd** | de complete ertsketen: drill (7,1) → belts (7,2)–(7,7) → inserter (7,8) → chest (7,9), **behalve** de belt op (7,5) |
| **De agent moet** | één belt op (7,5), richting rechts |
| **Juiste zetten** | 1 |
| **Beurtenbudget** | 6 |
| **Doelitem** | erts |
| **Random-vloer** | 0,309 % (F3) |
| **De vraag** | Leert het systeem überhaupt iets? Niets meer. |

Dit is het enige punt in het curriculum waar willekeurig bouwen af en toe
per ongeluk scoort. Dat is geen toeval maar de bestaansreden van de taak:
zonder variatie in de beloning is er geen gradient en leert PPO per
definitie niets (F3, DEC-01).

### t2_belt — het transport zelf

| | |
|---|---|
| **Voorgebouwd** | drill (7,1), inserter (7,8), chest (7,9) — begin en eind, niets ertussen |
| **De agent moet** | zes belts, (7,2) t/m (7,7), allemaal richting rechts |
| **Juiste zetten** | 6 |
| **Beurtenbudget** | 12 |
| **Doelitem** | erts |
| **Random-vloer** | 0,016 % (F3) |
| **Nieuw t.o.v. t1** | een **reeks** zetten die samen pas iets opleveren; vijf van de zes belts geven nul beloning |

Hier verschijnt het echte RL-probleem: credit assignment. Belt nummer één
levert niets op, pas de zesde zet de keten aan. De agent moet leren dat
tussenstappen waarde hebben zonder dat de beloning dat vertelt.

### t3_smelt — een tweede productielaag

| | |
|---|---|
| **Voorgebouwd** | drill (7,1) + belts (7,2)–(7,6); erts komt aanrijden en valt stil |
| **De agent moet** | inserter (7,7) → furnace (7,8) → inserter (7,9) → chest (7,10) |
| **Juiste zetten** | 4 |
| **Beurtenbudget** | 16 |
| **Doelitem** | **plaat** (erts → furnace → plaat) |
| **Random-vloer** | 0 % (F3) |
| **Nieuw t.o.v. t2** | een recept met twee lagen, drie nieuwe entiteitstypes, en inserters die in de juiste richting moeten staan |

Let op de volgorde: t3 vraagt **minder** zetten dan t2 maar is moeilijker.
Het aantal juiste zetten is niet de moeilijkheidsas — de diversiteit van
wat er geplaatst moet worden en de diepte van het recept zijn dat wel.

Vanaf hier scoort random nul. Zonder warm start van t2 is er geen enkel
leersignaal, en dat is de reden dat de curriculumvolgorde hard is en geen
voorkeur (DEC-01).

### t4_scratch — leeg grid

| | |
|---|---|
| **Voorgebouwd** | niets |
| **De agent moet** | de hele ertsketen: drill op het ertsveld, zes belts, inserter, chest |
| **Juiste zetten** | 9 |
| **Beurtenbudget** | 24 |
| **Doelitem** | erts |
| **Random-vloer** | 0 % (F3) |
| **Nieuw t.o.v. t3** | de agent moet zelf **beginnen** — de drill op de juiste plek op het ertsveld zetten, zonder enig ankerpunt |

Dit is de eindtoets van fase 2 (SC4). Wordt t4 opgelost door een policy die
t1–t3 heeft doorlopen, dan werkt de curriculumaanname en is de route naar
grotere problemen open. Lukt het niet, dan is dát het belangrijkste
resultaat van het project tot dan toe.

---

## Langs welke assen wordt het moeilijker

Vier assen, die niet gelijk oplopen. Dat is bewust: elke stap voegt er één
toe, zodat je bij een mislukking weet welke.

| As | t1 | t2 | t3 | t4 |
|---|---|---|---|---|
| Juiste zetten | 1 | 6 | 4 | 9 |
| Beurtenbudget | 6 | 12 | 16 | 24 |
| Verschillende entiteitstypes | 1 | 1 | 3 | 4 |
| Diepte van het recept | 1 (erts) | 1 (erts) | 2 (plaat) | 1 (erts) |
| Random-vloer | 0,309 % | 0,016 % | 0 % | 0 % |
| Ankerpunt aanwezig | ja, bijna alles | begin + eind | begin | **geen** |

De vloer is de eerlijkste maatstaf voor moeilijkheid: hij daalt met een
factor 20 van t1 naar t2 en valt daarna naar nul. Dat "nul" is geen klein
getalletje maar een categorieverschil — vanaf t3 kan geen enkele
hyperparameter iets betekenen zonder overdracht van een eerdere taak.

---

## Wat het curriculum nu **niet** test

Eerlijk opgeschreven, want dit bepaalt wat een geslaagde run waard is.

**1. Er is geen variatie.** Elke taak heeft één vaste layout, één vaste
ertsplek (7,1) en — bij t1 — het gat altijd op (7,5). Alle honderden
parallelle werelden zijn identiek, in elke episode. Een policy die t1
oplost heeft dus geleerd *"leg een belt op (7,5)"*, niet *"zoek het gat"*.

Dat is voldoende voor de vraag van fase 1 ("leert het systeem überhaupt
iets"), maar het is geen zoekgedrag, en het is de meest waarschijnlijke
reden als transfer naar t2 straks tegenvalt: een gememoriseerde coördinaat
draagt nergens naartoe. Zie Q9 in [`../.context/decisions.md`](../.context/decisions.md).

**2. Er is geen generalisatie over grid-grootte.** Alles is 12×12 en de
coördinaten in de scripted ketens zijn absoluut. Dat blokkeert niets tot
fase 4, maar de gefactoriseerde actie-head (fase 2) is de voorwaarde om
het later te kunnen.

**3. Er is geen enkele afweging.** Er is precies één goede layout, dus geen
keuze tussen sneller/goedkoper/compacter. Doorvoer optimaliseren is een
ander soort probleem dan een keten afmaken, en dat zit nergens in de ladder.

---

## Voorgestelde uitbreidingen

Niet gebouwd, wel vastgelegd. Volgorde is een voorstel, geen besluit.

| Idee | Wat het toevoegt | Wanneer |
|---|---|---|
| **t1b — gat op een willekeurige plek** | dwingt zoekgedrag in plaats van een gememoriseerde coördinaat; de goedkoopste test of t1 iets betekent | direct na SC1, vóór t2 |
| **Variatie op de ertsplek** | zelfde punt, een laag dieper: de hele keten schuift mee | bij t2/t4 |
| **Meerdere gaten** | van één zet naar een reeks, zonder de andere assen te veranderen | tussen t1 en t2 |
| **Doorvoerbeloning i.p.v. "produceert het"** | van "werkt het" naar "hoe goed werkt het"; maakt afwegingen mogelijk | na t4 |
| **Twee ketens tegelijk** | ruimteverdeling en conflicten tussen ketens | fase 4 |
| **Groter grid (64×64)** | schaal; vereist de gefactoriseerde head | fase 4 |

---

## Hoe een leersessie eruitziet

```powershell
# de run zelf -- minstens 3 seeds, anders is het een anekdote
python scripts/train.py --task t1_gap --seeds 0 1 2 --total-steps 500000

# de curves lezen
python scripts/plot_run.py experiments/runs/<naam>
```

Daarna, in deze volgorde:

1. `README.md` in de runmap invullen: hypothese, uitkomst, conclusie.
2. Regel in [`FINDINGS.md`](FINDINGS.md) §F5 — ook als het misging.
3. Statusregel hierboven bijwerken.
4. Entry in `.context/JOURNAL.md`.

Procedure in detail: `.claude/skills/rl-experiment/SKILL.md`.

---

*Last Updated: 2026-08-05*
