# Werken op twee machines

**Bron voor:** hoe laptop en trainings-PC samenwerken. Beslissingen:
DEC-05 (twee machines), DEC-09/DEC-10 (git + OneDrive).

---

## De opzet

| Machine | Rol | Specs |
|---|---|---|
| Laptop | ontwikkelen, tests, debuggen, kleine runs | Snapdragon X Elite, ARM64, **geen CUDA** |
| Trainings-PC | PPO-runs | RTX 5080 + Intel CPU |

**Twee synchronisatiekanalen, met verschillende taken:**

- **OneDrive** — synct de projectmap continu tussen beide machines. Dit is
  je werkbestand-sync: je kunt op de laptop iets aanpassen en het meteen op
  de PC draaien.
- **GitHub** — ongeveer één push per ontwikkelsessie. Dit is je
  versiegeschiedenis en het anker voor reproduceerbaarheid: elke
  experimentconfig krijgt een commit-hash mee.

OneDrive is dus de snelle laag, git de betrouwbare laag. Ze doen niet
hetzelfde werk.

---

## Twee valkuilen, en wat je ertegen doet

### 1. Een venv werkt niet op beide machines

De laptop is **ARM64**, de trainings-PC is **x64**. Een virtual environment
bevat gecompileerde binaries (numpy, straks torch met CUDA). Een `.venv` die
je op de laptop maakt is op de PC onbruikbaar — en omgekeerd.

Omdat OneDrive de hele projectmap synct, zou een `.venv` in de projectmap
naar de andere machine meegaan en daar stilletjes de verkeerde binaries
opleveren. Dat geeft foutmeldingen die eruitzien als codeproblemen maar het
niet zijn.

**Doe dit:** zet de venv **buiten** de projectmap, per machine.

```powershell
# op de laptop
python -m venv C:\venvs\factosim-laptop
C:\venvs\factosim-laptop\Scripts\Activate.ps1
pip install -r requirements.txt

# op de trainings-PC
python -m venv C:\venvs\factosim-pc
C:\venvs\factosim-pc\Scripts\Activate.ps1
pip install -r requirements.txt
pip install torch --index-url https://download.pytorch.org/whl/cu124
```

`.venv/` staat in `.gitignore`, maar `.gitignore` zegt OneDrive niets —
buiten de map zetten is de enige echte oplossing.

### 2. Trainingsartefacten vullen je OneDrive

Checkpoints en tensorboard-logs van een PPO-run zijn al snel honderden MB's
tot GB's. Ze staan in `.gitignore` (dus niet in de repo), maar OneDrive
synct ze wél — inclusief upload vanaf de trainings-PC.

**Doe dit:** schrijf runs naar een pad buiten OneDrive, bijv.
`C:\runs\factosim\`. `scripts/train.py` krijgt daarvoor een `--out`-flag.
Wat je wél wil bewaren — `config.json`, `metrics.csv`, de conclusie in
`README.md` — is klein en hoort juist wél in `experiments/` en in git.

---

## Sessieritme

**Begin van een sessie**

1. Check dat OneDrive klaar is met syncen (groen vinkje in de systray)
   vóór je git-commando's draait
2. `git pull` (of `git status` als de andere machine niets gepusht heeft)
3. `python -m pytest` — 39 groen

**Eind van een sessie**

1. `/session-end` — todo, journal, handoff, changelog bijwerken
2. `git add -A`, `git commit`, `git push`
3. OneDrive laten uitsyncen vóór je de machine afsluit

**Nooit tegelijk op beide machines in dezelfde map werken.** OneDrive lost
een gelijktijdige wijziging op met een conflictkopie (`bestand-DESKTOP.md`),
en in `.git/` is dat geen conflictkopie maar mogelijke corruptie. Eén
machine tegelijk, en wachten tot de sync klaar is.

---

## Als git en OneDrive toch botsen

Symptomen: `error: unable to write file`, `object file is empty`, of
bestanden met `-DESKTOP-XXXX` in de naam in `.git/`.

Herstel:

```powershell
git fsck --full            # wat is er stuk?
git status                 # staat de werkmap nog goed?
```

Is `.git/` beschadigd, dan is dat precies waarom er een GitHub-remote is:
kloon opnieuw naar een schone map en kopieer je ongecommitte werk erin
terug. Daarom is één push per sessie het minimum — niet minder.

---

*Last Updated: 2026-08-05*
