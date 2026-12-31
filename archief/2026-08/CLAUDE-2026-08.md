# Factorio.AI — PROJECT CONTEXT

Standalone project (geen Hestia-ecosysteem). Alles hieronder geldt voor
dit project alleen.

---

## PROJECT FILES

Project-management bestanden staan in `.context/`:

| Bestand | Wat |
|---|---|
| `.context/todo.md` | Wat er open staat, met de volgende actie bovenaan |
| `.context/JOURNAL.md` | Werklog per sessie: wat er gedaan is, wat er gemeten is, waar het vastliep |
| `.context/decisions.md` | Beslissingen + rationale (DEC-xx) en open vragen (Q-xx) |

**Lees bij start van elke sessie:** dit bestand → `.context/todo.md` → de
bovenste entry van `.context/JOURNAL.md`. Of draai `/session-start`.

---

## PROJECT OVERVIEW

**Naam:** Factorio.AI
**Type:** Research / Implementation (RL)
**Status:** 🔄 Fase 1 — simulator werkt, nog niet getraind
**Start:** 2026-08-05
**Owner:** Koen Van Bortel

---

## EINDDOEL

> "Een neuraal netwerk dat Factorio 1.1 speelt en uitspeelt door een raket
> te lanceren."

Dat is het eindpunt (DEC-06, DEC-07). Alles wat er nu staat is het
leertraject ernaartoe: eerst een eigen, snelle mini-simulator waar we alles
in kunnen meten, dan een curriculum van makkelijk naar moeilijk, dan
validatie tegen het echte spel, dan het echte spel zelf.

**De afstand is groot en dat is bekend.** Nu: 3 items, 6 entiteitstypes,
12×12 tegels. Een raket vraagt ~14 lagen diepe recepten, fluids, stroom,
onderzoek en een kaart van duizenden tegels. `docs/ROADMAP.md` legt uit hoe
de fasering die afstand overbrugt en waar het risico zit.

**Kernvraag van nu (fase 1):** leert het systeem überhaupt van een
startpositie naar een eindpositie te komen? Niets meer.

---

## SCOPE

### In scope (nu, fase 1-2)
- Gevectoriseerde mini-simulator (`factosim/sim.py`) — belts, drills,
  inserters, furnaces, assemblers, chests
- Batched RL-environment (`factosim/env.py`) — obs / actie / reward
- Curriculum (`factosim/tasks.py`) — groeit taak voor taak, DEC-22
- PPO-training op dat curriculum, met transfer tussen tasks

### In scope (later, v1)
- Blueprint-export en validatie tegen Factorio 1.1 (fase 3)
- Echte constanten, groottes, receptenboom, stroom, fluids, onderzoek (fase 4)
- Het echte spel aansturen via Lua-mod + RCON (fase 5)
- Raketlancering (fase 6)

### Out of scope
- **Factorio 2.0 / Space Age** — andere productsamenstellingen, zelfde
  kernmechanica. Dat is v2, na de raket in 1.1 (DEC-07)
- **Vision / pixels** — de mod-route geeft dezelfde informatie veel
  goedkoper
- Multi-agent, multiplayer
- Publieke release met game-assets (sprites zijn auteursrechtelijk)

### Success criteria
- [x] SC1 — PPO leert B.001 (gat in de belt dichten) betrouwbaar boven de
      random vloer, over minstens 3 seeds. **Gehaald 2026-08-07**: 0,998 over
      3 seeds tegen een vloer van 0,010 ([F27](docs/FINDINGS.md)). Eerder al
      gehaald op v2 (F5.1), maar die wereld bestaat niet meer
- [ ] SC2 — **Transfer werkt: de warme ketting bereikt een task waar de
      random vloer exact nul is.** Daar leert een policy from scratch per
      definitie niets (geen reward-variatie, geen gradient), dus aankomen ís
      het bewijs. Zo'n task staat nog niet in de ladder: de kandidaten van
      2026-08-06 zijn met DEC-22 weggehaald en worden herschreven zodra
      B.003 en B.004 hun antwoord hebben gegeven
- [ ] SC3 — Een geleerde layout exporteert naar een blueprint die in het
      echte spel daadwerkelijk items produceert
- [ ] SC4 — De hele ladder doorlopen met één doorgegeven policy
- [ ] SC5 — **Een raket gelanceerd in Factorio 1.1 door de agent**

> **SC2 was:** *"policy van t1 leert t2 sneller dan from scratch"* — een
> snelheidsvergelijking met een koude run. Vervangen op 2026-08-07
> (DEC-18): op de tasks waar transfer moet werken kán geen koude
> controlegroep bestaan, dus die vergelijking meet niets waar het ertoe doet.

---

## ARCHITECTUUR IN ÉÉN ALINEA

N environments zijn géén N processen maar een extra dimensie op elke
numpy-array: alles heeft vorm `(N, H, W)` en één tick voor 4096 werelden
kost evenveel numpy-calls als één tick voor 1 wereld. Geen `SubprocVecEnv`,
geen straggler-probleem. Details: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## FOLDER STRUCTURE

```
Factorio.AI/
├── CLAUDE.md              <- dit bestand
├── README.md              <- overzicht & navigatie
├── requirements.txt       <- dependencies
├── pyproject.toml         <- package + pytest config
├── .claude/
│   ├── commands/          <- /session-start, /session-end, /status, /bench, /experiment
│   ├── rules/             <- werkafspraken (response-style, verification, ...)
│   └── skills/            <- project-skills (factosim-dev, rl-experiment)
├── .context/              <- todo, journal, decisions
├── factosim/              <- de RL-kant: simulator + lerende agent
│   ├── sim.py             <- simulator
│   ├── env.py             <- RL-wrapper
│   ├── tasks.py           <- curriculum, groeit taak voor taak
│   ├── render.py          <- ASCII-debug
│   ├── bench.py           <- doorvoer + random baseline
│   ├── agents/            <- policies (random, scripted, leerbaar)
│   └── train/             <- PPO en trainingsloop
├── architect/             <- de planlaag: puur rekenen, geen leren
│   ├── tree.py            <- receptengraaf + rate-solver
│   └── power.py           <- MW -> reactoren, turbines, panelen
├── scripts/               <- losse runbare scripts (demo, train, export)
│   └── architect/         <- build_recipes, rocket_plan
├── tests/                 <- pytest: simulator-invarianten
│   └── architect/         <- invarianten van de solver
├── experiments/           <- runs (administratie, in git) + traces (gitignored)
├── docs/                  <- ARCHITECTURE, ROADMAP, FINDINGS, FACTORIO-DATA
│   └── architect/         <- ARCHITECT, PLANNER
└── data/                  <- ruwe data (data.raw dumps, blueprints)
```

**`factosim` versus `architect`.** Twee losse packages, en die scheiding is
opzet: `architect` bevat geen neurale of gevectoriseerde code en weet niets
van tegels, `factosim` weet niets van recepten voorbij zijn eigen `Config`.
De afhankelijkheid loopt één kant op — `architect` mag `factosim` gebruiken
om een kandidaat-layout te laten doorrekenen, nooit andersom.

---

## PROJECT PHASES

| Fase | Doel | Status |
|---|---|---|
| 0 | Simulator + environment + tests | ✅ Compleet |
| 1 | Eerste PPO op t1 — leert het überhaupt? | 🔄 Bezig |
| 2 | Curriculum t1→t4 met transfer | ⏳ Gepland |
| 3 | Blueprint-export + validatie tegen echt spel | ⏳ Gepland |
| 4 | Realisme: echte constanten, receptenboom, stroom, fluids | ⏳ Gepland |
| 5 | Het echte spel spelen (Lua-mod + RCON) | ⏳ Gepland |
| 6 | De raket | 💡 Richting |

Detail per fase: [`docs/ROADMAP.md`](docs/ROADMAP.md). Fase 2 toetst de
kernaanname van het project (draagt geleerd gedrag over?); fase 3 en 5 zijn
de brug naar het echte spel en het grootste risico.

---

## HARDE FEITEN (niet opnieuw afleiden)

Deze staan gemeten in [`docs/FINDINGS.md`](docs/FINDINGS.md) — dat is de
single source of truth voor meetresultaten. Kort:

1. **Random bouwen scoort nul op een leeg grid.** t1: 0,31%, t2: 0,016%,
   t3: 0%, t4: 0%. Geen reward-variatie = geen gradient = leert niets.
   Daarom is de volgorde t1 → t2 → t3 → t4 hard, met warm start.
2. **Doorvoer numpy ≈ 0,25M env-ticks/s**, vlak van 64 tot 4096 envs.
   Compute-bound, geen overhead. Rust/numba pas nadat de logica vaststaat.
3. **Trainen is nu haalbaar zonder herschrijving.** ~32 min per 1M
   env-steps op t1 (laptop), minder op de trainings-PC. Zie F6.

---

## WERKPRINCIPES

### Voor code in dit project
1. **Meet voordat je optimaliseert.** Elke performance-claim heeft een
   `bench.py`-getal, geen gevoel.
2. **Vectoriseer, altijd.** Een Python-loop over de N-dimensie is een bug.
   Loops over H/W-diagonaal in een fixed-point zijn OK.
3. **Versimpelingen zijn bewust.** Voeg detail pas toe als validatie tegen
   het echte spel laat zien dat het je resultaat verandert. Lijst:
   `docs/ARCHITECTURE.md` §Versimpelingen.
4. **Elke wijziging aan `sim.py` heeft een test.** De simulator is de
   fundering; een stille regressie daar vergiftigt alle trainingsresultaten.
5. **Reproduceerbaar.** Seed vastleggen, config bij de run opslaan.

### Voor RL-experimenten
- Nooit een training starten zonder baseline om tegen af te zetten.
- Één variabele per experiment. Twee wijzigingen = geen conclusie.
- Resultaat (goed én slecht) landt in `experiments/` + `.context/JOURNAL.md`.
- Zie `.claude/skills/rl-experiment/SKILL.md` voor de procedure.

---

## OPEN VRAGEN

Bijgehouden in [`.context/decisions.md`](.context/decisions.md) onder
"Open vragen". Actuele blockers staan in `.context/todo.md`.

---

## DOCUMENTATIE-REGELS (single source of truth)

| Soort informatie | Bron | Rest |
|---|---|---|
| Meetresultaten, baselines | `docs/FINDINGS.md` | verwijzen, niet kopiëren |
| Simulator-ontwerp & versimpelingen | `docs/ARCHITECTURE.md` | verwijzen |
| Spelregels in gewone taal, nakijklijst | `docs/SPELREGELS.md` | verwijzen |
| Fasering & volgende stappen | `docs/ROADMAP.md` | verwijzen |
| Werken op twee machines, venv, sync | `docs/WORKFLOW.md` | verwijzen |
| Beslissingen | `.context/decisions.md` (DEC-xx) | verwijzen via ID |
| Taken | `.context/todo.md` | niet dupliceren |
| Echte spel-constanten | `docs/FACTORIO-DATA.md` | `Config` is de code-bron |

Geen hardcoded cijfers in README's — verwijs naar de bron.

---

*Last Updated: 2026-08-05*
