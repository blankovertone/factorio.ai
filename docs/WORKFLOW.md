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

### Push gebeurt vanaf de thuis-PC

De remote is `git@github.com:blankovertone/factorio.ai.git` (SSH, privé).
De SSH-key staat op de thuis-PC; **de laptop heeft er geen**. Committen kan
overal, pushen alleen daar.

Praktisch betekent dat: werk je op de laptop, dan commit je lokaal en gaat
dat via OneDrive naar de thuis-PC, die het vervolgens pusht. Tot de eerste
push is OneDrive de enige kopie van je geschiedenis — reden om die push
niet te lang uit te stellen.

Wil de laptop later zelf kunnen pushen, dan is dat een ed25519-key
genereren en de publieke key in GitHub → Settings → SSH keys zetten.

---

## Wat sluit je uit van de OneDrive-sync?

| Map | Sync? | Waarom |
|---|---|---|
| `.venv` (x64) | ❌ **uitsluiten** | architectuur-specifieke binaries; breekt de andere machine |
| `.venv-werk` (ARM64) | ❌ **uitsluiten** | idem |
| `experiments/runs/` | ❌ **uitsluiten** | checkpoints en tensorboard-logs, al snel GB's |
| `__pycache__/` (overal) | ⚠️ optioneel | onschadelijk (bytecode is architectuur-onafhankelijk) maar wordt constant herschreven → sync-ruis |
| `.pytest_cache/` | ⚠️ optioneel | idem, klein |
| `.git/` | ✅ **laten syncen** | zie hieronder — dit is hoe je commits de thuis-PC bereiken |
| al het overige | ✅ laten syncen | dit is het werk |

### `.git/` moet mee — dat is geen slordigheid

Het is verleidelijk om `.git/` uit te sluiten, want dat is precies de map
waar OneDrive en git elkaar in de weg kunnen zitten. Maar in deze opzet
(DEC-10, DEC-11) is de laptop de plek waar je commit en de thuis-PC de plek
die pusht. **OneDrive is dus het transportmiddel voor je commits.** Sluit je
`.git/` uit, dan ziet de thuis-PC je werk wel maar je geschiedenis niet, en
valt de hele opzet uit elkaar.

De bescherming zit niet in uitsluiten maar in discipline: één machine
tegelijk, en wachten tot OneDrive groen is voor je git-commando's draait.

### Hoe je uitsluit — let op de valkuil

OneDrive heeft geen echte "negeer deze map"-instelling. De optie
*Instellingen → Account → Mappen kiezen* doet iets anders dan je wil: die
bepaalt wat er vanuit de cloud naar deze PC **gedownload** wordt. Zet je
`.venv` daar uit, dan verdwijnt hij lokaal — precies de map die je nodig
hebt.

Twee manieren die wél werken:

**A. Venv buiten de OneDrive-map** (simpelst, geen randgevallen)

```powershell
python -m venv C:\venvs\factosim-pc
C:\venvs\factosim-pc\Scripts\Activate.ps1
```

**B. Junction** — als je `.venv` tóch in de projectmap wil hebben staan.
OneDrive volgt junctions/symlinks niet, dus de inhoud gaat niet mee:

```powershell
# echte venv buiten OneDrive
python -m venv C:\venvs\factosim-pc
# junction in de projectmap
New-Item -ItemType Junction -Path .venv -Target C:\venvs\factosim-pc
```

Daarna werkt `.\.venv\Scripts\Activate.ps1` gewoon. Controleer na de eerste
sync eenmalig op de andere machine dat er niets van de venv is
overgekomen — dan weet je zeker dat het klopt.

Voor `experiments/runs/` geldt hetzelfde: makkelijkst is er nooit naartoe
schrijven, via de `--out`-flag van `scripts/train.py`.

---

## Twee valkuilen, en wat je ertegen doet

### 1. Een venv werkt niet op beide machines

De laptop is **ARM64**, de trainings-PC is **x64**. Een virtual environment
bevat gecompileerde binaries (numpy, straks torch met CUDA). Een `.venv` die
je op de laptop maakt is op de PC onbruikbaar — en omgekeerd.

**De opzet: twee venvs met een vaste naam per architectuur.**

| Map | Machine | Architectuur |
|---|---|---|
| `.venv` | trainings-PC | x64 (Intel) |
| `.venv-werk` | laptop | ARM64 |

Beide staan in de projectmap, maar zijn **uitgesloten van de
OneDrive-sync** — dat is wat het werkbaar maakt. `.gitignore` sluit ze ook
uit (`.venv*/`), maar let op: `.gitignore` zegt OneDrive niets. De
OneDrive-uitsluiting is een aparte instelling en de enige die telt.

**Laptop — al opgezet.** Native ARM64 Python 3.12.10, echte venv op
`C:\venvs\factosim-werk` met een junction in de projectmap:

```powershell
.\.venv-werk\Scripts\Activate.ps1
```

Zo is hij opgezet (voor als het ooit opnieuw moet):

```powershell
winget install --id Python.Python.3.12 --source winget --scope user
$py = "$env:LOCALAPPDATA\Programs\Python\Python312-arm64\python.exe"
& $py -m venv C:\venvs\factosim-werk
New-Item -ItemType Junction -Path .venv-werk -Target C:\venvs\factosim-werk
.\.venv-werk\Scripts\Activate.ps1
pip install -r requirements.txt
```

> ⚠️ Gebruik **niet** de Microsoft Store-Python op deze machine: dat is een
> x64-build die onder emulatie draait (`platform.machine()` geeft `AMD64`
> op een ARM64-OS). Native scheelt ~15 % op de simulatie — zie F8.
> Controleer altijd met `python -c "import platform; print(platform.machine())"`.

**Trainings-PC — nog te doen:**

```powershell
python -m venv C:\venvs\factosim-pc
New-Item -ItemType Junction -Path .venv -Target C:\venvs\factosim-pc
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install torch --index-url https://download.pytorch.org/whl/cu124
```

**Controle als het misgaat:** krijg je op één machine een importfout op
numpy of torch die er niet uitziet als een codefout, check dan of de
OneDrive-uitsluiting nog staat. Een gesynchroniseerde venv van de andere
architectuur is de meest waarschijnlijke oorzaak.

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
2. `git add -A`, `git commit`
3. `git push` — alleen vanaf de thuis-PC (zie hierboven)
4. OneDrive laten uitsyncen vóór je de machine afsluit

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
