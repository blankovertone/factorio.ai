# SESSION HANDOFF — SC1 gehaald

**Datum:** 2026-08-06
**Status:** ✅ Fase 1 afgerond — PPO leert t1 over 3 seeds
**Volgende actie:** Q9 (coördinaat of concept?), dan Q11 (layout-viewer)

---

## WAAR WE STAAN

De eerste echte trainingsrun is gedraaid en **SC1 is gehaald**:
`frac_nonzero` 1,000 ± 0,000 over 3 seeds, tegen een random vloer van
0,341 %. Details in [`docs/FINDINGS.md`](../docs/FINDINGS.md) §F5.1–F5.3 en
in `experiments/runs/2026-08-05-t1_gap/`.

Het onverwachte deel: de policy haalt 52 items waar de scripted referentie
er 26 haalt. Hij plaatst een **tweede drill** op (8,2) die op de bestaande
belt uitvoert, en dicht daarna pas het gat. `ScriptedAgent` is dus geen
bovengrens meer op `mean_produced` (F5.2).

### Nieuw in deze sessie
| Wat | Waar |
|---|---|
| Uitleg van alle metrieken en begrippen | `docs/METRICS.md` |
| De ladder t1→t4 met status en assen van moeilijkheid | `docs/CURRICULUM.md` |
| Curves plotten uit `metrics.csv` | `scripts/plot_run.py` |
| Eerste 3-seed resultaat | `experiments/runs/2026-08-05-t1_gap/` |
| matplotlib toegevoegd | `requirements.txt` |

---

## DE TWEE VRAGEN VOOR VOLGENDE SESSIE

Beide staan uitgeschreven in [`decisions.md`](decisions.md); hier de kern.

### Q11 — visueel kunnen verifiëren wat de agent bouwt
**De behoefte:** nu is de enige manier om een resultaat te beoordelen een
ASCII-render of een curve. Dat is te indirect om zélf te controleren of de
agent iets zinnigs heeft gebouwd. F5.2 (de tweede drill) is ontdekt door
handmatig een layout te renderen in een wegwerp-script — dat hoort een
gereedschap te zijn.

**Voorstel om mee te beginnen:** `scripts/plot_layout.py` naast
`plot_run.py`. Laadt een checkpoint, draait één episode, en tekent een
matplotlib-raster: gekleurde tegels per entiteitstype, pijlen voor
richting, erts als achtergrond, itemaantal bij de kist. De zes bouwstappen
naast elkaar, zodat de **volgorde** zichtbaar is — bij t1 bleek die
betekenisvol (drill vóór belt).

**Open keuze:** matplotlib-raster (goedkoop, geen assets) versus echte
Factorio-sprites (mooier, maar auteursrechtelijk en niet publiceerbaar).

### Q10 — weet het model dat een drill 3×3 is?
**Nee.** In `sim.py` is elke entiteit 1×1 en voert een drill uit naar de ene
tegel in zijn richting. In Factorio 1.1 is een electric mining drill 3×3
met de output op één tegel aan de rand, een furnace 2×2, een assembler 3×3.
Bewuste versimpeling, `ARCHITECTURE.md` §6.

**Waarom het nu al bijt:** de tweede drill op (8,2) staat pal naast de
drill op (7,1). Met echte 3×3-groottes overlappen die en is de plaatsing
illegaal. De geleerde strategie is dus niet één-op-één overdraagbaar naar
het echte spel.

**Te beslissen:** fase 3 (blueprint-export mapt 1×1 naar echte groottes) of
fase 4 (de sim krijgt echte groottes)? Het verschil is of de agent tijdens
fase 2 al leert ruimte te reserveren, of dat we dat later moeten afleren.

---

## OOK NOG OPEN

- **Runmappen kunnen elkaar overschrijven.** `train.py:142` bouwt de naam
  als `<datum>-<taak>`, zonder tijd. Twee runs van dezelfde taak op dezelfde
  dag delen dus een map: `seed*/checkpoint.pt` en `config.json` worden
  overschreven, terwijl `README.md` blijft staan (`train.py:177`) — nieuwe
  cijfers met een oude conclusie eronder. Vandaag net niet misgegaan omdat
  `--smoke` er `-smoke` achter plakt. Voorstel: `%Y-%m-%d-%H%M` in de
  mapnaam, en weigeren te schrijven in een bestaande niet-lege runmap.
- **Q9 — coördinaat of concept?** Het gat zit altijd op (7,5). Goedkope
  toets: de t1-checkpoint evalueren met het gat elders. Zakt
  `frac_nonzero` naar nul, dan is er een `t1b` nodig vóór t2. Dit eerst,
  het kost één evaluatie en bepaalt de volgorde van fase 2.
- **`illegal_penalty` te licht** — de agent herhaalt zinloze zetten
  (illegal_rate 0,26–0,66). Onschadelijk op t1, risico vanaf t2. Experiment
  waard, geen stille constante-wijziging.
- **`settle_ticks` 600 vs 100** — 3,4× gratis snelheid (F7), nog niet
  gedaan.
- **Nog niets gepusht.** Deze PC kan het wel (SSH-key opzetten); OneDrive
  is nu de enige kopie van de geschiedenis.
- **PC-cijfers voor F2/F6/F7** — die zijn nog van de laptop.

---

## TECHNISCHE CONTEXT

- **Deze machine:** trainings-PC, x64, RTX 5080, `.venv` in de projectmap
- **Laptop:** ARM64 Snapdragon, `.venv-werk`, geen CUDA — ontwikkelen/debuggen
- Nooit tegelijk op beide machines werken; OneDrive laten uitsyncen vóór git

```powershell
.\.venv\Scripts\Activate.ps1

python scripts/demo.py                 # sanity check -> 35 platen
python -m pytest                       # 50 invarianten
python scripts/train.py --task t1_gap --seeds 0 1 2 --total-steps 500000
python scripts/plot_run.py experiments/runs/<naam>
```

---

**Handoff compleet.**
