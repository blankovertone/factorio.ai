# Journal — Factorio.AI

Werklog per dag. Nieuwste bovenaan.

**Gerelateerd:** [todo.md](todo.md) ·
[decisions.md](decisions.md)

---

## 2026-08-07 — Sessie 7: het palette

### Work completed
- **Het palette gebouwd** (DEC-16): elke task deelt alleen de entiteitstypes
  uit die hij zelf uit de keten weglaat. Mechaniek is **action masking** —
  `env.action_mask()`, toegepast in `ppo.py` (rollout én update), in
  `evaluate()`, in `trace_episode.py` en in `random_actions()`. De policy
  houdt zijn 2162 logits, dus de netwerkvorm blijft gelijk en warm start
  blijft één `load_state_dict`
- **Het palette volgt uit de task**, afgeleid uit `weglaten`/`extra` in
  `tasks._step`. Een los in te stellen palette kan iemand vergeten mee te
  verbreden, en dan is een task onoplosbaar zonder dat iets dat meldt
- **De hele ladder opnieuw gemeten** met én zonder palette, uit dezelfde
  random-stroom per task (`baselines.py --palette both`, nieuw)
- Testsuite **177 → 216**, groen. De twee die ertoe doen: de scripted agent
  mag op geen enkele task een geweigerde actie kiezen, en zonder palette is de
  random-trekking bit-identiek aan die van vóór vandaag — anders was F13/F15
  niet meer te reproduceren
- Het palette gaat mee in `config.json` van een run
- **Terminologie gelijkgetrokken tussen code en tekst.** "trede" heet nu
  overal `task` — de code zei dat al (`tasks.py`, `class Task`, `--task`).
  Bewust niet `step`: dat woord is bezet door `build_steps`, `env-steps`,
  `sim.step()`. "palet" → `palette`, "masker" → `action_mask()`. Regel plus
  woordenlijst in `.claude/rules/code-style.md` §Taal

- **Checkpoints naar de share.** `default_ckpt_root()` wijst nu naar
  `\\192.168.0.175\home\sim_telemetry_data\factosim\checkpoints` in plaats
  van `%LOCALAPPDATA%`. Reden: een checkpoint bestond alleen op de machine
  die hem trainde, en het curriculum vraagt juist dat B.002 warm start vanaf
  B.001 — die twee hoeven niet dezelfde machine te zijn. `--ckpt-out` blijft
  de ontsnapping buiten het netwerk, en `checkpoint.txt` in de runmap wijst
  ongewijzigd naar het bestand. Getest: run schrijft 76,1 MB naar de share,
  en een warm start van B.002 vanaf dat checkpoint werkt

### Environment & installations
Geen installaties. Gedraaid op de trainings-PC (`.venv`, torch 2.13.0+cu130).
Nieuw in gebruik: de share `\\192.168.0.175\home\sim_telemetry_data` voor
checkpoints — bereikbaar en schrijfbaar geverifieerd.

### Meetresultaten
**F18** en **F18.1** in [`docs/FINDINGS.md`](../docs/FINDINGS.md).

Het zwaarste cijfer: **de negen één-zet-tasks krijgen een 1,9× tot 14,7×
hogere vloer, de vier nul-tasks bewegen niet.** B.004 en B.005 blijven exact
nul over 20 480 potjes, B.012 en B.013 blijven op 1 à 4 treffers. Het palette
helpt precies de tasks die al leerbaar waren — warm start blijft de enige
route naar de andere vier.

Tweede cijfer, uit een smoke run (één seed, geen leerclaim): met het palette
legt de policy een **belt** op (7,5) en haalt 26 erts, waar hij gisteren een
inserter neerzette (F17.1).

### Decisions made
- **DEC-16** — het palette, als masker en niet als kleinere actieruimte

### Blockers / issues
- **`illegal_rate` blijft 0,34–0,43.** De policy herhaalt zijn zet zodra de
  belt ligt in plaats van `klaar` te zeggen. Het palette doet daar niets aan
  (F18.1); dat is een reward-experiment
- **Oude checkpoints zijn zonder masker getraind.** F5, F11 en F17 zijn
  daarmee geen directe vergelijking meer met wat er nu gemeten wordt
- **De multi-tile-beslissing van sessie 6 heeft nog steeds geen DEC.** Het
  nummer 16 is vandaag naar het palette gegaan; multi-tile wordt DEC-17
- B.008 (0,73 % → nu 1,96 %) blijft onverklaard uit F15 — thema C

### Next steps
- [ ] B.001 opnieuw meten mét palette, 3 seeds — dat is het nieuwe SC1-cijfer
- [ ] Daarna B.002, warm gestart vanaf B.001
- [ ] De ongemaskeerde vloer van B.001 uitsplitsen naar scorend type (toetst
      waarom de winst 1,9× is en geen 3,7×)

---

## 2026-08-07 — Sessie 6: entiteiten krijgen echte groottes

*Achteraf genoteerd op 2026-08-07; details staan in
[`docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md) §2 en DEC-17.*

### Work completed
- **Multi-tile entiteiten**: drill 3×3, furnace 2×2, assembler 3×3.
  Uitvoertegel = midden van één zijde. Q10 daarmee beantwoord
- Uitvoertegel als **19e observatiekanaal** — de agent hoeft anker +
  richting + grootte + de zijde-middenformule niet zelf af te leiden
- **Warm start**: `--init`, `init_state`, `laad_warm_start()` — de blocker
  van sessie 5
- Parallelle laddermeting (5,8×, F16), sprites + rotatie in de viewer,
  `--kies mislukt` in `trace_episode.py`, gewichten los van administratie met
  timestamp in de mapnaam (Q12)
- Spec eerst uitgeschreven en door Koen goedgekeurd, dán gebouwd. Zijn drie
  beslissingen: ertsveld blijft 2×2 · de agent ziet de uitvoertegel · furnace
  en assembler gaan in dezelfde stap mee
- Testsuite 154 → 177. Ankertest: alle groottes terug op 1×1 geeft exact de
  oude simulator terug
- torch 2.13.0+cpu en matplotlib in `.venv-werk` — de laptop kan nu ook
  trainen en plotten

### Meetresultaten
F15 (de ladder blijft staan), F16 (parallelisme), F17.1/17.2/17.3 (de smoke
run) in [`docs/FINDINGS.md`](../docs/FINDINGS.md). F1 staat nu op 24 platen.

### Blockers / issues
- Documentatie liep achter: `ARCHITECTURE.md` §Entiteiten en `SPELREGELS.md`
  (R0, R6, R8, R33, R34) zijn nog niet bijgewerkt, en de multi-tile-beslissing
  heeft nog geen DEC-nummer (wordt DEC-17)

---

## 2026-08-06 — Sessie 5: het curriculum herbouwd als basisladder

### Work completed
- **Migratie uitgevoerd en geverifieerd** (de openstaande blocker van sessie
  4). Alle drie de seeds omgezet; `frac_nonzero` blijft 1,000 en de
  tweede-drill-strategie van F5.2 overleeft. De gewichtsomzetting klopt dus,
  niet alleen de actie-afbeelding
- **Q9 beantwoord — en het antwoord is negatief** (F11): de policy heeft
  *"leg een belt op (7,5)"* geleerd, geen zoekgedrag. Met het gat elders
  scoort hij 0,0000 op alle drie de seeds, ónder de random vloer.
  `scripts/q9_gap.py` erbij
- **Curriculum herbouwd als B-ladder** (DEC-15): één component per task,
  vast en variabel als aparte assen. B.001 t/m B.013 gebouwd, met vloer en
  plafond gemeten. Namen zonder beschrijving — die staat alleen in
  `docs/CURRICULUM.md`
- **De keten is parametrisch** (`tasks._keten`): drill → omhoog/omlaag naar
  de kistrij → horizontaal. Vectorieel, geen loop over N. Met gelijke rijen
  komt er bit-identiek de oude layout uit, en dat is getest — anders zijn de
  bestaande metingen niet meer vergelijkbaar
- **`ScriptedAgent` volgt nu het doelplan van de task zelf** in plaats van
  een hardgecodeerde keten, zodat er geen tweede kopie van de layout bestaat
- **`scripts/traces_ladder.py`** — traces per task plus een index op
  `experiments/traces/index.html`; alle cijfers daarin uit de env afgeleid
- **Opgeruimd:** t2/t3/t4 weg, `t1_gap` → `b001`, 487 MB aan checkpoints
  (smoke-run + v1) verwijderd, 22 bestanden met verwijzingen bijgewerkt
- Testsuite **86 → 154**, groen

### Environment & installations
Geen.

### Meetresultaten
**F11** (coördinaat, geen concept), **F12** (B.002 heeft een eigen gradient +
de vloer is minder precies dan we hem opschreven), **F13** (de vloer valt van
een klif bij meer dan één zet), **F14** (0,8 van 20 cores, runtimes per
commando) — alle in [`docs/FINDINGS.md`](../docs/FINDINGS.md).

Het zwaarste cijfer: **vier van de dertien tasks hebben een random vloer van
exact nul**. Die zijn zonder warm start onleerbaar, ongeacht hyperparameters.

### Decisions made
- **DEC-15** — de basisladder vervangt t1–t4; DEC-01 vervalt (de redenering
  blijft, de concrete volgorde niet)
- **N18** in SPELREGELS — een inserter kan in de sim niet op de grond leggen,
  dus Koens inserter-ketting bestaat hier niet. Strenger dan het spel, dus
  toegestaan onder DEC-14
- Naamgeving: `B.001` voor tasks, `E.001` voor losse experimenten. Een
  nummer ligt vast zodra er een meting aan hangt

### Blockers / issues
- **Warm start bestaat niet.** `ppo.py:105` maakt altijd een vers netwerk.
  Zonder dat is een derde van de ladder onbereikbaar (F13) en is transfer
  niet te meten
- **B.003 t/m B.013 zijn gebouwd vóór Koen ze kon nakijken** — de omgekeerde
  volgorde van de afspraak in `docs/CURRICULUM.md`. Niets getraind, dus niets
  verloren, maar de goedkeuring staat open. Afspraak aangescherpt
- **19 van 20 cores staan stil** (F14). Verwacht, maar de laddermeting kan
  ~10× korter

### Next steps
- [ ] Warm start (`--init`) — voorwaarde voor alles
- [ ] Parallelisme: tasks in aparte processen
- [ ] Grafisch overzicht met resultaten per task
- [ ] De 13 tasks op realisme controleren, dan pas trainen

---

## 2026-08-06 — Sessie 4: nakijkronde tegen het echte spel

### Work completed
- **`docs/SPELREGELS.md` geschreven** — alle 47 regels van de simulator in
  gewone taal, expres opgezet om afgekeurd te worden. Koen (kent Factorio)
  heeft ze regel voor regel nagekeken; 17 bevindingen (N1–N17) in §10
- **Meetgereedschap om mee te kunnen kijken**: `factosim/explain.py`
  (acties en celtoestand in mensentaal), `factosim/trace.py` +
  `viewer.py` + `scripts/trace_episode.py` (schaakbord in de terminal,
  zelfstandige HTML met schuifbalk over de bouwstappen). Beide uit dezelfde
  trace, zodat ze niet uiteen kunnen lopen. Viewer in Chrome nagekeken
- **Twee echte bugs gevonden en gefixt** in `sim.py`: een inserter kon uit
  een drill pakken (gaf een 3-tegel-keten die Factorio niet kent), en bij
  samenvloeiende belts won de laagste index in plaats van de doorlopende belt
- **De klok geijkt** tegen 1.1 via de wiki: `furnace_ticks` 32→48,
  `inserter_ticks` 12→18, `assembler_ticks` 30→15. Drill en belt bleken al
  exact in verhouding te staan
- **Actie- en observatieformaat v2**: 3457→2162 acties (richting weg bij
  furnace/assembler/chest), 17→18 kanalen (beurtnummer), en een
  klaar-actie erbij
- **`factosim/train/migrate.py`** — v1-checkpoints omzetten in plaats van
  weggooien, zodat de SC1-run niet verloren gaat
- `docs/FACTORIO-DATA.md` was leeg en heeft nu drill, furnace, belt,
  inserter en assembler met een "echt vs factosim"-kolom

### Environment & installations
Geen. Torch staat nog steeds niet in `.venv-werk` — dat is precies waarom de
gewichtsmigratie hier niet gedraaid kon worden.

### Meetresultaten
F1 herijkt (35 → 23 platen), F3 herijkt, **F9** (de ijking en de twee bugs)
en **F10** (de illegale-zet-boete) nieuw in
[`docs/FINDINGS.md`](../docs/FINDINGS.md).

Het zwaarste cijfer: **t2 scoort 0 van 40 960 potjes** waar het eerst
0,016 % deed. De sluiproute die random daar gebruikte bestaat in Factorio
niet en is terecht weg — maar t2 heeft nu geen eigen gradient meer.

### Decisions made
- DEC-12 spelregels op papier, nagekeken door een speler
- DEC-13 actie- en observatieformaat v2, met migratie
- DEC-14 de sim mag strenger zijn dan het spel, nooit ruimer
- Q11 (layout-viewer) beantwoord en afgesloten; Q10 flink aangescherpt

### Blockers / issues
- **De gewichtsmigratie is nooit uitgevoerd.** Geschreven en de
  actie-afbeelding is volledig getest, maar de laptop heeft geen torch.
  Moet op de trainings-PC gedraaid en geverifieerd worden
- **SC1 is geen geldig vergelijkingspunt meer.** Dat resultaat staat op een
  andere actieruimte, observatie en klok. Opnieuw meten vóór fase 2
- **§9 van SPELREGELS (V1–V10) is nog niet nagekeken** — die bepaalt de
  volgorde van fase 3 en 4

### Next steps
- [ ] Trainings-PC: migratie draaien en verifiëren
- [ ] SC1 opnieuw meten op v2, 3 seeds
- [ ] §9 van SPELREGELS afmaken
- [ ] `illegal_rate` opnieuw meten nu de klaar-actie bestaat

---

## 2026-08-06 — Sessie 3: SC1 gehaald, meetgereedschap gebouwd

### Work completed
- **Eerste echte trainingsrun op t1**: 3 seeds, 512 envs, 500k env-steps op
  de RTX 5080. `frac_nonzero` 1,000 ± 0,000 → **SC1 gehaald** (F5.1)
- **Geverifieerd wat de policy daadwerkelijk bouwt** door de eindlayout te
  renderen — niet uit de curve afgeleid. Bleek een strategie die de
  scripted referentie verslaat (F5.2)
- **`docs/METRICS.md`** — uitleg van alle begrippen en van elke kolom in
  `metrics.csv`, met per metriek "wat je wil zien". Geschreven omdat de
  cijfers wel gemeten maar niet leesbaar waren voor wie er niet dagelijks
  in zit
- **`docs/CURRICULUM.md`** — de ladder t1→t4 uitgeschreven: wat elke task
  voorbouwt, wat de agent moet doen, hoeveel juiste zetten, en langs welke
  assen het moeilijker wordt. Met een statustabel om per run bij te werken
- **`scripts/plot_run.py`** — curves uit `metrics.csv`, met een berekende
  leerdrempel en het leermoment als verticale lijn in alle panelen
- Vier open vragen genoteerd: Q9 (coördinaat of concept), Q10
  (entiteitsgroottes), Q11 (layout-viewer), Q12 (administratie synct niet)

### Environment & installations
| Tool | Versie | Locatie | Doel |
|---|---|---|---|
| matplotlib | 3.11.1 | `.venv` (trainings-PC) | `scripts/plot_run.py` |

Nog **niet** geïnstalleerd in `.venv-werk` op de laptop — nodig zodra daar
geplot wordt.

### Meetresultaten
F5.1 (SC1), F5.2 (de tweede drill), F5.3 (criticus herstelt, illegale
zetten niet) in [`docs/FINDINGS.md`](../docs/FINDINGS.md). Run:
`experiments/runs/2026-08-05-t1_gap/`.

### Decisions made
Geen nieuwe DEC — er is gemeten, niet van koers veranderd. Wel vier open
vragen erbij (Q9–Q12).

### Blockers / issues
- **De experimentadministratie staat op één machine** (Q12).
  `experiments/runs/` is uitgesloten van de sync én gitignored, dus
  `config.json`, `metrics.csv`, `curves.png` en de run-README van de
  SC1-run bestaan alleen op de trainings-PC
- **Runmappen kunnen elkaar overschrijven** — `train.py:142` gebruikt
  `<datum>-<task>` zonder tijd
- `illegal_rate` loopt op naar 0,26–0,66; de boete weegt niet op tegen de
  beloning. Onschadelijk op t1, risico vanaf t2

**Opgelost deze sessie:** SSH-key op de trainings-PC opgezet en
`git push -u origin main` gedaan. `main` volgt `origin/main` — OneDrive is
niet langer de enige kopie van de geschiedenis. De laptop kan nog steeds
niet zelf pushen (geen key daar).

### Next steps
- [ ] Q9: t1-checkpoint evalueren met het gat elders — coördinaat of concept?
- [ ] Q11: `scripts/plot_layout.py` — visuele verificatie van een layout
- [ ] Q12: administratie scheiden van checkpoints
- [ ] Timestamp in de runmapnaam

---

## 2026-08-05 — Sessie 2: richting vastgelegd, git-repo, trainingsbudget gemeten

### Work completed
- **Open vragen Q1–Q5 beantwoord** → DEC-05 t/m DEC-09. Kort:
  - Training op een aparte PC met RTX 5080 + Intel CPU (deze laptop blijft
    ontwikkelmachine)
  - Einddoel: neuraal netwerk dat Factorio 1.1 uitspeelt met een
    **raketlancering** — factosim is het leertraject, geen doel op zich
  - Referentie is Factorio 1.1; 2.0/2.1 met Space Age is v2
  - Git-repo aangemaakt, remote nog te kiezen
  - Geen numba/Rust in fase 1
- **`docs/ROADMAP.md` herschreven** rond de raket als eindpunt: fase 4
  (realisme: receptenboom, stroom, fluids, onderzoek), fase 5 (het echte
  spel via Lua-mod + RCON) en fase 6 (de raket) zijn nu kernfases in plaats
  van "richting". Afstand tot het doel expliciet benoemd.
- **Trainingsbudget gemeten** (F6) en een gratis 3,4× gevonden in
  `settle_ticks` (F7)
- `git init`, `.gitattributes` voor line endings, eerste commit
  `9234095`. `.claude/settings.local.json` bewust niet in de repo
  (machine-specifiek)
- Bevestigd: **factosim draait zonder Factorio-installatie**. Het spel is
  pas nodig vanaf fase 3

### Meetresultaten
- F6: ~32 min per 1M env-steps op t1, ~12–15 min op t3 (laptop)
- F7: `settle_ticks` 600→60 houdt `frac_nonzero` op exact 0,309 % maar
  gaat 3,4× sneller. Reward-schaal verandert wel → experiment, geen
  stille instelling

### Decisions made
- DEC-05 training op RTX 5080-PC
- DEC-06 einddoel is het echte spel uitspelen met een raket
- DEC-07 Factorio 1.1 is de referentie, raketlancering = v1
- DEC-08 geen numba in fase 1
- DEC-09 git-repo

### Vervolg dezelfde dag — Q6 t/m Q8 beantwoord
- **GitHub, privé** (DEC-11). GCM is al geïnstalleerd en als system
  credential helper geconfigureerd, dus geen SSH-key en geen `gh` CLI
  nodig — browser-auth bij de eerste push. Repo wordt handmatig
  aangemaakt.
- **Map blijft in OneDrive** (DEC-10): OneDrive doet de continue sync
  tussen de machines, git ongeveer één push per sessie.
- Daaruit volgden twee concrete valkuilen die nu vastgelegd zijn in
  `docs/WORKFLOW.md`:
  1. Een venv mag **niet** in de projectmap — laptop is ARM64, PC is x64,
     en OneDrive zou de verkeerde binaries meesturen
  2. Checkpoints/tensorboard horen buiten OneDrive, anders sync je GB's
- `docs/WORKFLOW.md` toegevoegd; README en requirements aangepast zodat de
  venv-instructie niet meer naar de projectmap wijst

- Remote gezet op `git@github.com:blankovertone/factorio.ai.git` (privé,
  SSH). Deze laptop heeft geen SSH-key — `ssh -T git@github.com` geeft
  `Permission denied (publickey)`. De key komt op de thuis-PC, die de
  eerste push doet. Bewust zo gelaten.
- Venv-conventie vastgelegd: `.venv` = trainings-PC (x64),
  `.venv-werk` = laptop (ARM64), beide uit de OneDrive-sync. `.gitignore`
  gebruikt nu `.venv*/`
- **Ontdekt dat de systeem-Python een x64-build onder emulatie was** op
  deze ARM64-machine. Native ARM64 Python 3.12.10 geïnstalleerd via winget
  en `.venv-werk` daarmee opgezet (echte map `C:\venvs\factosim-werk`,
  junction in het project — zo blijft hij buiten de OneDrive-sync)
- Beide omgevingen gemeten (F8): native is ~15–18 % sneller op de pure
  simulatie, maar de volledige env-loop is een wisselend beeld. Aanwijzing
  dat `observe()` net zo goed een knelpunt is als `sim.py`

### Blockers / issues
- Nog niets gepusht. Tot de eerste push vanaf de thuis-PC is OneDrive de
  enige kopie van de geschiedenis.

### Next steps
- [ ] Op de thuis-PC: SSH-key opzetten en `git push -u origin main`
- [ ] Trainings-PC: venv buiten de map, torch met CUDA, tests groen, bench opnieuw
- [ ] PPO-skelet op t1
- [ ] `settle_ticks`-experiment (600 vs 100, 3 seeds)

---

## 2026-08-05 — Sessie 1: projectsetup

### Work completed
- Bestaande code gelezen: `sim.py`, `env.py`, `tasks.py`, `render.py`,
  `bench.py`, `demo.py` + README
- Vastgesteld dat de code niet uitvoerbaar was zoals hij stond: relatieve
  imports zonder package → verplaatst naar `factosim/` (DEC-02)
- `scripts/demo.py` en `scripts/baselines.py` losgetrokken van de package
- Alle drie de entry points gedraaid en gevalideerd tegen de README-claims:
  demo geeft 35 platen, baselines geven t1 0,309 % / t2 0,016 % / t3 0 % /
  t4 0 % — exact reproduceerbaar
- Projectstructuur opgezet: `.claude/` (commands, rules, skills),
  `.context/`, `docs/`, `tests/`, `experiments/`
- README opgeknipt: overzicht in README, detail in
  `docs/ARCHITECTURE.md`, `docs/FINDINGS.md`, `docs/ROADMAP.md`,
  `docs/FACTORIO-DATA.md` (DEC-04)
- **Testsuite geschreven en groen: 39 tests** (23 op `sim.py`, 16 op
  `env.py` + tasks). Geen bugs gevonden — het bestaande gedrag is nu
  vastgelegd, inclusief twee dingen die eerder aannames waren: de
  deterministische tiebreak bij samenvloeiende belts (laagste bron-index
  wint) en dat t1 daadwerkelijk oplosbaar is met één belt op (7,5)

### Environment & installations
| Tool | Versie | Locatie | Doel |
|---|---|---|---|
| Python (systeem) | 3.11.9 **x64 onder emulatie** | Microsoft Store | oude runtime, niet meer gebruiken |
| Python (venv) | 3.12.10 **native ARM64** | `%LOCALAPPDATA%\Programs\Python\Python312-arm64` | runtime laptop |
| numpy | 2.5.1 | `.venv-werk` | simulator |
| pytest | 9.1.1 | `.venv-werk` | tests |
| torch | ❌ niet geïnstalleerd | — | PPO fase 1, op de trainings-PC |

`.venv-werk` is een junction naar `C:\venvs\factosim-werk` — de echte map
staat buiten OneDrive. Activeren:
`.\.venv-werk\Scripts\Activate.ps1`

**Hardware:** Snapdragon X Elite X1E80100, 12 cores, ARM64, Adreno X1-85 GPU.
Geen CUDA. Dit is relevant voor Q1.

### Meetresultaten
Doorvoer 0,20–0,28 M env-ticks/s (vlak van 256 tot 4096 envs) — zie F2 in
[`docs/FINDINGS.md`](../docs/FINDINGS.md). Baselines per task: F3.
Testsuite: F4.

### Decisions made
- DEC-01 curriculum t1→t4 is verplicht (volgt uit F3)
- DEC-02 code naar package `factosim/`
- DEC-03 numpy blijft referentie-implementatie
- DEC-04 docs gesplitst per bron

### Blockers / issues
- Q1: onduidelijk waar de training gaat draaien — deze machine heeft geen
  CUDA. Blokkeert het inrichten van de PPO-stap.

### Next steps
- [ ] Open vragen Q1–Q5 beantwoorden
- [ ] Trainingsplatform kiezen, torch installeren
- [ ] PPO-skelet op t1

---

## Template voor nieuwe dagen

```markdown
## YYYY-MM-DD — Sessie N: [onderwerp]

### Work completed
-

### Environment & installations
| Tool | Versie | Locatie | Doel |
|---|---|---|---|

### Meetresultaten
- (verwijs naar docs/FINDINGS.md; geen cijfers dupliceren)

### Decisions made
- DEC-xx:

### Blockers / issues
-

### Next steps
- [ ]
```

---

## Archief

*Oudere entries worden hier maandelijks naartoe verplaatst.*
