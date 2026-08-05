# Beslissingen & open vragen

Nieuwe entries bovenaan. Elke beslissing krijgt een ID (DEC-xx) zodat
andere documenten ernaar kunnen verwijzen zonder te kopiëren.

---

## OPEN VRAGEN

*Geen open vragen. Nieuwe vragen komen hier als Q9 e.v.*

---

## BESLISSINGEN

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
