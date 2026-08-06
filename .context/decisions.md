# Beslissingen & open vragen

Nieuwe entries bovenaan. Elke beslissing krijgt een ID (DEC-xx) zodat
andere documenten ernaar kunnen verwijzen zonder te kopiëren.

---

## OPEN VRAGEN

### Q12 · 2026-08-06 · De experimentadministratie synct niet mee
`experiments/runs/` is op beide machines uitgesloten van de OneDrive-sync
(DEC-10, `docs/WORKFLOW.md`) én staat in `.gitignore`. Dat was bedoeld om
checkpoints van GB's buiten de cloud te houden, maar het treft de hele map:
`config.json`, `metrics.csv`, `curves.png` en de run-`README.md` — precies
de artefacten die een resultaat reproduceerbaar maken (DEC-09) — bestaan
daardoor maar op één machine en in geen enkele backup.
**Zichtbaar geworden:** het SC1-resultaat van 2026-08-05 staat volledig op
de trainings-PC. Op de laptop is er morgen niets van terug te vinden behalve
wat er in `docs/FINDINGS.md` §F5 is overgeschreven.
**Grootteverhouding:** per run ~1 MB aan administratie tegen ~380 MB aan
checkpoints. De scheiding is scherp genoeg om anders te leggen.
**Voorstel:** `train.py` een aparte `--ckpt-out` geven die default buiten
OneDrive schrijft, en `experiments/runs/` weer laten syncen én committen —
dan reist de administratie mee en blijven alleen de gewichten lokaal.
**Te beslissen:** dat, of de administratie handmatig kopiëren naar een
gesyncte map na elke run.

### ~~Q11~~ · beantwoord 2026-08-06 → zie DEC-12
Visuele verificatie van wat de agent bouwt. Opgelost met een
schaakbordweergave (ASCII + zelfstandige HTML met schuifbalk), gevoed uit
één trace zodat terminal en browser gegarandeerd hetzelfde tonen. Geen
sprites: auteursrechtelijk en op 12×12 minder leesbaar dan gekleurde vlakken
met letters. `scripts/trace_episode.py`.

### Q10 · 2026-08-06 · Wanneer krijgen entiteiten echte groottes?
**Stand van zaken (feit, geen vraag):** in `sim.py` is elke entiteit 1×1 en
voert een drill uit naar de ene tegel in zijn richting. In Factorio 1.1 is
een electric mining drill 3×3 met de output op één tegel aan de rand, een
furnace 2×2 en een assembler 3×3. Bewuste versimpeling, vastgelegd in
[`docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md) §6.
**Gevolg dat nu al zichtbaar is:** de tweede drill die de policy op (8,2)
zet (F5.2) staat pal naast de drill op (7,1) — met echte 3×3-groottes
overlappen die en is de plaatsing illegaal. De geleerde strategie is dus
niet één-op-één overdraagbaar naar het echte spel.
**Bijgewerkt 2026-08-06 na de nakijkronde** (`docs/SPELREGELS.md` N1, N4,
N7, N10, N15):
- De echte plaatsingsregel is ruimer dan gedacht — een drill mag staan zodra
  er erts in zijn **5×5-mijngebied** ligt, niet in zijn 3×3-footprint. Onze
  regel (drill alleen op erts) is dus **strikter** dan het spel, en dat is de
  veilige kant: alles wat de agent leert is plaatsbaar. Besloten die strenge
  regel te houden (N4).
- Echte groottes lossen F5.2 **niet** op: ook met 3×3-footprints passen er
  2 tot 6 drills rond het ertsveld. De gratis tweede drill is een
  kostenprobleem (V2), geen geometrieprobleem.
- Goed nieuws: één actie plaatst de hele footprint, dus de actieruimte hoeft
  niet te groeien en een 3×3-drill kost één beurt, geen negen (N15).
- Complicatie: de groottes lopen onderling niet gelijk (drill 3×3, furnace
  2×2, assembler 3×3), dus uitlijning wordt zelf onderdeel van het probleem.

**Nog te beslissen:** fase 3 (export mapt) of fase 4 (sim krijgt groottes).
Het argument voor fase 4 én vóór fase 2 is dat transfer een verkeerde les
anders in een policy bakt die we daarna meeslepen. Kosten: multi-tile
entiteiten in `sim.py`, ertsveld naar 3×3, en SC1 opnieuw meten.

---

## BESLISSINGEN

### DEC-14 · 2026-08-06 · De sim mag strenger zijn dan het spel, nooit ruimer

Bij elke afwijking tussen `factosim` en Factorio 1.1 kiezen we de kant die
**minder** toelaat dan het echte spel.

**Rationale.** Een te strenge sim kost onvolledigheid: de agent ontdekt
bepaalde legale layouts nooit. Een te ruime sim kost geldigheid: hij leert
layouts die in het spel niet bestaan, en dat merk je pas bij de
blueprint-export in fase 3 — het duurste moment om erachter te komen.

**Concreet toegepast** (`docs/SPELREGELS.md` N4, N9):
- Een drill mag bij ons alleen op erts, terwijl het spel al plaatsing
  toestaat zodra er erts in het 5×5-mijngebied ligt.
- Een inserter mag niet uit een drill pakken. Dat wás een bug: het gaf een
  keten van 3 tegels die in Factorio niet bestaat.

**Prijs die we accepteren:** de agent vindt nooit de truc waarbij een drill
half naast het ertsveld hangt en er met zijn mijngebied in reikt. Dat kost
pas iets als we optimale layouts willen — fase 4/5.

---

### DEC-13 · 2026-08-06 · Actie- en observatieformaat v2

Actieruimte van 3457 naar **2162**, observatie van 17 naar **18** kanalen.

**Wat er veranderde:**
- Furnace, assembler en chest krijgen geen richting meer aangeboden. Die doet
  mechanisch niets — niet bij ons en niet in het spel — en maakte 1296 van de
  3456 bouwacties tot exacte duplicaten (N14).
- Een **klaar-actie** erbij. Die beëindigt alleen de bouwfase; de wereld
  loopt de resterende ticks uit. Zou klaar zeggen de episode inkorten, dan
  kost het productie en gebruikt geen agent het (N16).
- Het **beurtnummer** als observatiekanaal. Zonder dat kan de agent vroeg
  gedrag niet van laat onderscheiden — op t4 (24 beurten) is dat het verschil
  tussen bouwen en afmaken.

**Rationale voor nu en niet later:** alle drie raken dezelfde codering en
breken dezelfde checkpoints. Ze samen doen kost één migratie in plaats van
drie. En fase 2 is transfer — wat daar in een policy gebakken wordt, sleep
je mee.

**Breekpunt opgevangen:** `factosim/train/migrate.py` zet v1-gewichten om in
plaats van ze weg te gooien. Nieuw obs-kanaal krijgt gewicht nul, de vier
duplicaat-acties worden gemiddeld met `+log(4)` op de bias, de klaar-actie
start op bias −10. Gemigreerde policy gedraagt zich daardoor aanvankelijk
identiek. De actie-afbeelding is getest (`tests/test_migrate.py`); **de
gewichtsoperatie zelf is nog niet gedraaid** — de laptop heeft geen torch.

---

### DEC-12 · 2026-08-06 · Spelregels op papier, nagekeken door een speler

`docs/SPELREGELS.md` legt alle 47 regels van de simulator vast in gewone
taal, met per regel wat het echte spel doet. Koen (kent Factorio) heeft ze
regel voor regel nagekeken; de bevindingen staan als N1–N17 in §10.

**Rationale.** De versimpelingen stonden wel in `ARCHITECTURE.md` §6, maar
implementeerder-first. Daardoor was niet toetsbaar of ze klóppen. Eén
nakijkronde leverde twee echte bugs, drie verkeerde constanten en drie
ontbrekende mogelijkheden op — dingen die anders pas in fase 3 boven water
waren gekomen.

**Werkafspraak die hieruit volgt:** een wijziging aan `sim.py` of `Config`
die het gedrag raakt, krijgt een regel in `SPELREGELS.md` en een oordeel
erbij. `ARCHITECTURE.md` §6 blijft de bron voor *wat* er versimpeld is;
`SPELREGELS.md` §9 rangschikt diezelfde keuzes naar *risico*.

**Bijvangst:** één regel in §6 bleek helemaal geen versimpeling — een
volgepakte belt staat in het spel óók stil (N12). Doorgestreept.

---

### DEC-11 · 2026-08-05 · Privé GitHub-repo via SSH, push vanaf de thuis-PC
**Beslissing:** de remote is `git@github.com:blankovertone/factorio.ai.git`,
privé (antwoord op Q6 en Q8). Authenticatie via SSH. De key wordt op de
thuis-PC opgezet; de laptop heeft er (nog) geen.
**Rationale:** privé omdat het project game-assets en `data.raw`-dumps gaat
raken; publiek maken kan later alsnog, andersom niet echt.
**Gevolg:**
- **Vanaf deze laptop kan niet gepusht worden** — `ssh -T git@github.com`
  geeft `Permission denied (publickey)`. Commits blijven lokaal en bereiken
  de thuis-PC via de OneDrive-sync (DEC-10).
- De eerste push komt dus van de thuis-PC. Tot dat moment is OneDrive de
  enige kopie van de geschiedenis.
- Wil de laptop later zelf pushen: ed25519-key genereren en de publieke
  key in GitHub → Settings → SSH keys zetten. Alternatief is de remote op
  HTTPS zetten; Git Credential Manager is al geconfigureerd en doet dan
  browser-auth.

### DEC-10 · 2026-08-05 · Map blijft in OneDrive; git synct per sessie
**Beslissing:** de projectmap blijft in OneDrive (antwoord op Q7). OneDrive
doet de continue sync tussen laptop en trainings-PC; GitHub krijgt ongeveer
één push per ontwikkelsessie. Geen live git-sync nodig.
**Rationale:** OneDrive geeft directe beschikbaarheid op beide machines
zonder push/pull-ritueel voor elke kleine wijziging. Git is er voor
versiegeschiedenis en reproduceerbaarheid, niet voor bestandstransport.
**Gevolg — twee dingen die hierdoor géén default meer zijn:**
- De venv mag **niet** in de projectmap staan: laptop is ARM64, PC is x64,
  en OneDrive zou de verkeerde binaries meesturen. Venv per machine buiten
  OneDrive.
- Trainingsartefacten (checkpoints, tensorboard) horen buiten OneDrive,
  anders sync je gigabytes. `scripts/train.py` krijgt een `--out`-flag.
- Discipline: nooit tegelijk op beide machines werken, en OneDrive laten
  uitsyncen vóór je git-commando's draait.
Uitgeschreven in [`docs/WORKFLOW.md`](../docs/WORKFLOW.md).

### DEC-09 · 2026-08-05 · Git-repo, code draait los van de machine
**Beslissing:** het project komt in git (antwoord op Q4). Lokale repo
aangemaakt, `.gitignore` sluit checkpoints, `data.raw`-dumps en
game-assets uit.
**Rationale:** RL-resultaten zijn niet reproduceerbaar zonder commit-hash
bij de run, en de code moet op de trainings-PC draaien zonder handmatig
kopiëren.
**Gevolg:** elke experimentconfig krijgt de commit-hash mee. Remote nog te
kiezen (Q6), map staat nog in OneDrive (Q7).

### DEC-08 · 2026-08-05 · Doorvoer is nu geen probleem — geen numba in fase 1
**Beslissing:** geen numba of Rust in fase 1 (antwoord op Q5). Blijft staan
voor fase 4, DEC-03 ongewijzigd.
**Rationale:** gemeten op deze laptop (F6): 1M env-steps op t1 kost ~32
min, op t3 ~15 min. Een PPO-run van 2–5M env-steps is dus 1–3 uur hier, en
minder op de trainings-PC. Dat is werkbaar. Bovendien ligt er nog 3,4×
gratis in `settle_ticks` (F7) vóór een herschrijving nodig is — eerst dat
oogsten, dan pas naar de compiler kijken.
**Gevolg:** fase 1 kan direct starten. Herzien zodra grids groter worden
of het curriculum langer.

### DEC-07 · 2026-08-05 · Factorio 1.1 is de referentie, raketlancering = v1
**Beslissing:** v1 ent op Factorio 1.1 (antwoord op Q4-versie). Doel van v1
is een raketlancering — dat is "uitgespeeld" in 1.1. Factorio 2.0/2.1 met
Space Age, ruimteschepen en andere planeten is een volgende versie.
**Rationale:** 1.1 is een afgesloten, stabiel doel met een duidelijke
eindconditie. 2.0 heeft andere productsamenstellingen maar dezelfde
kernmechanica, dus het werk transfereert.
**Gevolg:** `docs/FACTORIO-DATA.md` richt zich op 1.1. De techtree naar de
raket is de scope-bepaler voor fase 4 en verder.

### DEC-06 · 2026-08-05 · Einddoel is een neuraal netwerk dat het echte spel uitspeelt
**Beslissing:** het einddoel is een agent die via een neuraal netwerk
Factorio speelt en het spel uitspeelt met een raketlancering (antwoord op
Q3). factosim is geen doel op zich maar het leertraject ernaartoe.
**Rationale:** dat maakt fase 3 (validatie tegen het echte spel) en fase 5
(interface met het spel) kernonderdelen in plaats van optioneel, en het
maakt realisme in fase 4 noodzakelijk in plaats van cosmetisch.
**Gevolg:** roadmap herschreven met de raket als eindpunt. De afstand
tussen "3 items op een 12×12 grid" en "raket" is groot en expliciet
benoemd in `docs/ROADMAP.md`.

### DEC-05 · 2026-08-05 · Training draait op een aparte PC met RTX 5080
**Beslissing:** trainen gebeurt op een aparte machine met een NVIDIA RTX
5080 en een Intel CPU (antwoord op Q1). Deze ARM-laptop blijft de
ontwikkel- en debugmachine.
**Rationale:** CUDA is nodig zodra het netwerk groter wordt; op de laptop
is torch CPU-only.
**Gevolg:**
- Ontwikkelen, tests en kleine runs kunnen gewoon hier — factosim heeft
  geen GPU nodig en geen Factorio-installatie.
- Op de 5080 verschuift het knelpunt: de policy-forward is dan snel en de
  **simulator wordt de bottleneck**, want die draait op de CPU. Daar wordt
  DEC-03/DEC-08 (numba/Rust) op termijn relevanter dan hier.
- Performance-metingen moeten opnieuw op die machine — F2 en F6 zijn
  laptop-cijfers.

### DEC-04 · 2026-08-05 · Docs gesplitst per bron
**Beslissing:** meetresultaten in `docs/FINDINGS.md`, ontwerp in
`docs/ARCHITECTURE.md`, fasering in `docs/ROADMAP.md`. README en CLAUDE.md
verwijzen, kopiëren geen cijfers.
**Rationale:** de oorspronkelijke README bevatte alles door elkaar. Cijfers
op meerdere plekken = stale cijfers zodra er getraind wordt.
**Gevolg:** één plek bijwerken na een meting.

### DEC-03 · 2026-08-05 · numpy blijft de referentie-implementatie
**Beslissing:** `sim.py` niet herschrijven in Rust/numba tot de logica
vaststaat (fase 4). De numpy-versie blijft daarna het ijkpunt waartegen een
snellere versie tick-voor-tick gevalideerd wordt.
**Rationale:** F2 laat zien dat het compute-bound is — een herschrijving
levert dus wél snelheid op, maar elke wijziging in de simulatielogica moet
dan twee keer. De logica verandert nu nog te vaak.
**Open:** Q5 kan dit naar voren halen voor alleen numba.

### DEC-02 · 2026-08-05 · Losse scripts naar package `factosim/`
**Beslissing:** `sim.py`, `env.py`, `tasks.py`, `render.py`, `bench.py`
verplaatst naar `factosim/`; `demo.py` naar `scripts/`.
**Rationale:** de bestanden gebruikten relatieve imports (`from .sim import`)
en de README documenteerde `python -m factosim.bench`, maar er was geen
package — de code was zoals hij stond niet uitvoerbaar.
**Gevolg:** `python -m factosim.bench`, `python scripts/demo.py` en
`python scripts/baselines.py` werken; alle drie gedraaid en gevalideerd.

### DEC-01 · 2026-08-05 · Curriculum t1→t4 is verplicht, geen voorkeur
**Beslissing:** trainen gebeurt in de volgorde t1 → t2 → t3 → t4, telkens
met de policy van de vorige taak als startgewichten. Nooit direct op t4.
**Rationale:** F3 in [`docs/FINDINGS.md`](../docs/FINDINGS.md) — random
scoort 0 % op t3 en t4. Reward altijd nul = gradient nul = leert per
definitie niets, ongeacht learning rate of looptijd.
**Gevolg:** transfer tussen taken moet werken; dat wordt expliciet gemeten
in fase 2 en niet aangenomen.

---

*Last Updated: 2026-08-05*
