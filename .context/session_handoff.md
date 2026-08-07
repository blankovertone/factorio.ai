# SESSION HANDOFF — entiteiten hebben echte groottes, de keten draait end-to-end

**Datum:** 2026-08-07 (sessie 6)
**Status:** 🔄 Fase 1 — sim en env herbouwd met multi-tile entiteiten. Eerste
smoke run op de nieuwe wereld gedraaid en geslaagd.
**Volgende actie:** `.context/todo.md` §PRIORITEIT 0 — het **palet**-voorstel,
en daarvan eerst het meetdeel.

---

## WAAR WE STAAN

De aanleiding van vandaag was een waarneming van Koen in de viewer: de drill
stond als één vakje op het bord terwijl hij er negen hoort te beslaan. Dat is
Q10, open sinds sessie 3, en het is nu doorgevoerd.

**De keten werkt end-to-end op de nieuwe wereld.** `frac_nonzero` 0,996 op
B.001 in een smoke run van 50k steps. Eén seed, dus geen leerclaim — maar
sim, env, training, checkpoint en viewer sluiten op elkaar aan.

### Doorgevoerd

| Wijziging | Waar |
|---|---|
| **Multi-tile entiteiten** — drill 3×3, furnace 2×2, assembler 3×3 | `sim.py`, `tasks.py` |
| Uitvoertegel = midden van één zijde | `sim.py` |
| Uitvoertegel als 19e observatiekanaal (S44) | `env.py` |
| Warm start — `--init`, `init_state`, `laad_warm_start()` | `train.py`, `ppo.py` |
| Parallelle laddermeting — 5,8× | `baselines.py` |
| Sprites uit de wiki + rotatie + multi-tile weergave | `viewer.py`, `data/sprites/` |
| Een mislukte wereld eruit lichten — `--kies mislukt` | `trace_episode.py` |
| Gewichten los van administratie, timestamp in de mapnaam | `train.py` |
| torch 2.13.0+cpu en matplotlib in `.venv-werk` | — |

**177 tests groen** (was 154).

### De spec is gevolgd

`docs/SPEC-MULTITILE.md` (S1–S45) is uitgeschreven, door Koen goedgekeurd met
drie beslissingen, en daarna pas gebouwd. Dat is de afspraak uit
`CURRICULUM.md` §"Hoe een trede tot stand komt", die vorige sessie geschonden
werd.

Koens beslissingen: ertsveld blijft **2×2** · de agent **ziet** waar het erts
eruit komt · furnace en assembler gaan **in dezelfde stap** mee.

De belangrijkste test die daaruit volgde: met alle groottes terug op 1×1
levert de simulator exact de oude 23 platen. Daardoor is elke afwijking
eenduidig — de wereld is veranderd, niet het ankerwerk.

---

## 🚨 EERST DIT — het palet

Staat volledig uitgeschreven in [`todo.md`](todo.md) §PRIORITEIT 0. Kort:

**Geef de agent per trede alleen de stukken die hij nodig heeft.** B.001
alleen belts, latere tredes belt én inserter.

De aanleiding is gemeten (F17.1): de policy loste B.001 op met een **inserter**
op (7,5) in plaats van een belt — die overbrugt het gat. Werkt, levert zelfs
27 erts tegen 26 van het script, maar het betekent dat de trede niet leert wat
we dachten.

Mechaniek: **action masking**, niet een kleinere actieruimte. De netwerkvorm
blijft dan gelijk over alle tredes en warm start blijft werken.

**Begin met het meetdeel:** `random_actions` het masker laten respecteren en
de floors opnieuw draaien. Half uur werk, harde cijfers. Pas daarna PPO.

---

## HET ZWAARSTE RESULTAAT VAN VANDAAG

**F17.2 — F11 is gereproduceerd op de nieuwe wereld, nu zichtbaar.**

De B.001-policy op B.002 (waar het gat verspringt): **84 van 512 werelden**,
16,4 %. Bij zuivere memorisatie van één positie verwacht je 20 % — het gat
komt uit vijf posities. In een mislukte wereld speelt hij zes beurten lang
dezelfde zet, vijf keer geweigerd.

Dat is precies waarom B.002 bestaat, en het is nu cel voor cel te zien in
plaats van als een enkel getal.

**Bijvangst: F10 bevestigd.** `illegal_rate` klimt naar 0,58 en de trace laat
zien waarom — hij herhaalt zijn ene zet. De klaar-actie bestaat sinds vandaag
maar is in 50k stappen niet geleerd.

---

## OOK NOG OPEN

- **B.008 ging omhoog van 0,52 % naar 0,73 %** (F15) en dat is onverklaard.
  Vermoeden: een 3×3-drill heeft 12 legale ankerposities op het 2×2-veld en
  meer daarvan leveren toevallig een werkende uitvoertegel op. Uitzoeken
  vóórdat dit als baseline gebruikt wordt — dit hoort bij thema C.
- **Documentatie loopt achter.** `ARCHITECTURE.md` (§Entiteiten, §6),
  `SPELREGELS.md` (R0, R6, R8, R33, R34) en een **DEC-16** voor de
  multi-tile-beslissing moeten nog bijgewerkt. `SPEC-MULTITILE.md` is
  voorlopig de bron. F1 staat nu op **24 platen** (was 23) — vastgelegd in de
  test, nog niet in FINDINGS.
- **Thema B** — het ladderoverzicht met resultaten per trede (vloer, plafond,
  behaald) bestaat nog niet. `experiments/traces/index.html` toont alleen wat
  een trede *vraagt*.
- **Thema C** — B.003 t/m B.013 wachten nog steeds op Koens oordeel.
- **E.002** (transfer, SC2) moet nog geschreven worden. De E-conventie staat
  wel in `CURRICULUM.md`: **B schrijft geheugen, E leest alleen.**
- **Taal:** Factorio- en RL-termen blijven Engels in de chat (belt, inserter,
  drill, checkpoint, smoke run). Codebase en docs blijven Nederlands.

---

## TECHNISCHE CONTEXT

- **Trainings-PC:** x64, RTX 5080, `.venv`
- **Laptop:** ARM64, `.venv-werk` — heeft nu **wél** torch (2.13.0+cpu) en
  matplotlib, dus trainen en plotten kan hier ook. Traag, maar bruikbaar
- Pushen kan alleen vanaf de trainings-PC

```powershell
.\.venv-werk\Scripts\Activate.ps1

python -m pytest                       # 177 invarianten
python scripts/demo.py                 # 24 platen
python scripts/baselines.py            # 13 tredes, 87 s op 12 processen
python scripts/traces_ladder.py        # traces + index van de ladder
python scripts/train.py --smoke        # korte lus, geen claim
python scripts/plot_run.py <runmap>    # leercurves -> curves.png
python scripts/trace_episode.py --checkpoint <pad> --kies mislukt --n-envs 512
```

### Waar het geheugen landt

| Wat | Waar | Reist mee |
|---|---|---|
| `config.json`, `metrics.csv`, README, `checkpoint.txt` | `experiments/runs/<datum-tijd-trede>/` | ja |
| `checkpoint.pt` | `%LOCALAPPDATA%/factosim/checkpoints/<zelfde naam>/` | nee |

Dat lost Q12 op. `--init` volgt de wijzer in `checkpoint.txt` vanzelf, en de
mapnaam bevat nu de tijd zodat runs elkaar niet meer overschrijven.

---

## LEESVOLGORDE VOLGENDE SESSIE

1. [`todo.md`](todo.md) §PRIORITEIT 0 — het palet
2. [`docs/FINDINGS.md`](../docs/FINDINGS.md) F15 t/m F17
3. [`docs/SPEC-MULTITILE.md`](../docs/SPEC-MULTITILE.md) — wat er gebouwd is
4. `experiments/traces/index.html` in een browser

---

**Niets gecommit.** De werkkopie bevat de hele sessie.
