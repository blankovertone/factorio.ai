# SESSION HANDOFF — de basisladder staat, warm start ontbreekt

**Datum:** 2026-08-06 (sessie 5)
**Status:** 🔄 Fase 1 — curriculum herbouwd als B-ladder, 13 tredes gebouwd
en gemeten. Nog niets getraind op v2.
**Volgende actie:** `.context/todo.md` §PRIORITEIT 0 — thema A (parallelisme)
en C (tredes controleren); D (geheugen) pas als C af is.

---

## WAAR WE STAAN

Het curriculum is opnieuw opgezet (DEC-15). Aanleiding: **F11** — de policy
die B.001 "haalde" bleek een coördinaat gememoriseerd te hebben. Met het gat
op een andere plek scoort hij 0,0000 op alle drie de seeds, ónder de random
vloer. Wat er stond was geen vaardigheid.

De nieuwe ladder isoleert daarom **één component per trede** en zet vast en
variabel als aparte assen. Namen: `B.001` … `B.013`, voorloopnullen, geen
beschrijving in de naam — die staat alleen in
[`docs/CURRICULUM.md`](../docs/CURRICULUM.md).

### Het zwaarste cijfer van deze sessie

**De random vloer valt weg zodra er meer dan één zet nodig is** (F13):

| zetten | vloer |
|---|---|
| 1 (negen tredes) | 0,23 – 0,56 % |
| 2 (B.012, B.013) | 0 – 0,010 % |
| 6 t/m 14 (B.004, B.005) | **0 van 20 480** |

Geen geleidelijke afname maar een klif. Gevolg: **vier van de dertien tredes
zijn zonder warm start onleerbaar** — daar is de gradient exact nul en doet
geen enkele hyperparameter iets. Dat maakt punt 1 van de todo geen
verbetering maar een voorwaarde.

### Wat er technisch bij kwam

- **De keten is parametrisch** (`tasks._keten`): drill op het ertsveld →
  meteen omhoog of omlaag naar de rij van de kist → horizontaal naar de
  inserter. Volledig vectorieel, geen loop over N. Met gelijke rijen komt er
  **bit-identiek** de oude B.001-layout uit — vastgelegd in
  `test_keten_met_vaste_rijen_is_de_oude_layout`, anders zijn F3/F5/F11/F12
  niet meer met nieuwe metingen te vergelijken.
- **Bochten werken** (geverifieerd, niet aangenomen): handgebouwde L-keten
  levert 37 erts in 1200 ticks. Let op dat een bocht voor de agent twee
  zetten is die samen moeten kloppen.
- **`scripts/traces_ladder.py`** maakt per trede traces + een index op
  `experiments/traces/index.html`. Alle cijfers daarin worden uit de env
  afgeleid, niet uit CURRICULUM gekopieerd.
- **Testsuite 93 → 154**, groen.

---

## 🚨 MORGEN — vier thema's, zie `.context/todo.md` §PRIORITEIT 0

| | Thema | Kern |
|---|---|---|
| **A** | Parallelisme | 19 van 20 cores staan stil (F14); tredes in aparte processen maakt de laddermeting 28,6 min → ~3 min |
| **B** | Grafisch tonen | de index toont nu alleen wat een trede *vraagt*; er moet het *resultaat* bij, gevoed uit een gecommitte `experiments/results.csv` (lost Q12 op) |
| **C** | Tredes controleren | B.003–B.013 nakijken, en toetsen of de F13-cijfers realistisch zijn |
| **D** | Geheugen opbouwen | warm start (`--init`), dan B.002 trainen, dan het transfer-experiment |

A en B maken het werk sneller en zichtbaar; C en D zijn het eigenlijke doel.
Pas als de tredes kloppen mag er een geheugen op gebouwd worden.

### Waarom de volgorde zo is

Warm start (D) is geen verbetering maar een **voorwaarde**: F13 laat zien dat
vier van de dertien tredes een random vloer van exact nul hebben. Daar is de
gradient nul en doet geen enkele hyperparameter iets. Maar het heeft geen zin
daaraan te beginnen zolang C niet af is — dan bouw je een geheugen op tredes
waarvan niet vaststaat dat ze meten wat ze horen te meten.

---

## PROCESAFSPRAAK DIE IS GESCHONDEN

`docs/CURRICULUM.md` §"Hoe een trede tot stand komt" zegt: eerst uitschrijven
en tonen, Koen kijkt of logica en complexiteit kloppen, **dan** pas bouwen.
Deze sessie zijn B.003 t/m B.013 in één keer gebouwd én gemeten voordat Koen
ze kon zien. Er is niets getraind, dus niets verloren — maar de goedkeuring
staat open en werk dat terug moet is duurder dan werk dat nooit gemaakt is.

De afspraak is aangescherpt: **"werk uit tot B.013" betekent specificeren,
niet bouwen.** Eén trede tegelijk door de keten, bouwen loopt nooit vooruit
op goedkeuring.

---

## OPEN BESLISSINGEN VAN KOEN

- **B.003 t/m B.013**: houden, aanpassen of schrappen? Nummers liggen pas
  vast als er een meting aan hangt, dus alleen B.001 en B.002 staan vast
- **B.010/B.011 (kist ontbreekt)** — voegt dat iets toe boven B.008/B.009?
  Een kist heeft geen richting en geen recept
- **De plaatketen** (furnace, twee inserters) is nog niet gespecificeerd.
  Koen: eerst zien hoe vlot we tot B.013 komen

---

## TECHNISCHE CONTEXT

- **Trainings-PC:** x64, RTX 5080, `.venv` in de projectmap — hier gewerkt
- **Laptop:** ARM64, `.venv-werk`, geen torch
- Nooit tegelijk op beide machines; OneDrive laten uitsyncen vóór git
- Pushen kan alleen vanaf de trainings-PC

```powershell
.\.venv\Scripts\Activate.ps1

python scripts/demo.py                 # 0,2 s  · sanity check, 23 platen
python -m pytest                       #  11 s  · 154 invarianten
python scripts/traces_ladder.py        # 2,2 s  · traces + index van de ladder
python scripts/baselines.py            # 4,6 min · vloer per trede
```

Runtimes gemeten in **F14**, samen met de reden dat de machine er niets van
merkt: numpy is hier single-threaded (de vectorisatie zit in de N-dimensie,
niet over cores) en zonder netwerk doet de GPU niets. Een trainingsrun van
3 seeds × 500k is ~17 minuten bij 1 677 steps/s.

Schijf opgeruimd deze sessie: 487 MB (smoke-run + v1-checkpoints). Over: de
drie v2-checkpoints van de SC1-run (229 MB) plus de administratie.

---

## LEESVOLGORDE VOLGENDE SESSIE

1. [`.context/todo.md`](todo.md) §PRIORITEIT 0
2. [`docs/CURRICULUM.md`](../docs/CURRICULUM.md) — de ladder en de
   werkverdeling
3. [`docs/FINDINGS.md`](../docs/FINDINGS.md) F11 t/m F14
4. `experiments/traces/index.html` in een browser

---

**Gecommit** als `3f45d72` na het afsluiten van de sessie.
