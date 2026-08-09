# Werken op twee machines

**Bron voor:** hoe laptop en trainings-PC samenwerken. Beslissingen:
DEC-05 (twee machines), DEC-09/DEC-10 (git + OneDrive).

---

## De opzet

| Machine | Rol | Specs |
|---|---|---|
| Laptop | ontwikkelen, tests, debuggen, kleine runs | Snapdragon X Elite, ARM64, **geen CUDA** |
| Trainings-PC | PPO-runs | RTX 5080 + Intel CPU |

**Twee synchronisatiekanalen, met verschillende rollen:**

- **OneDrive** — synct de projectmap continu tussen beide machines. Dit is
  je werkbestand-sync: je kunt op de laptop iets aanpassen en het meteen op
  de PC draaien.
- **GitHub** — ongeveer één push per ontwikkelsessie. Dit is je
  versiegeschiedenis en het anker voor reproduceerbaarheid: elke
  experimentconfig krijgt een commit-hash mee.

OneDrive is dus de snelle laag, git de betrouwbare laag. Ze doen niet
hetzelfde werk.

### Push gebeurt vanaf de trainings-PC

De remote is `git@github.com:blankovertone/factorio.ai.git` (SSH, privé).
De ed25519-key staat op de trainings-PC (`pc5080`); **de laptop heeft er
geen**. Committen kan overal, pushen alleen daar.

De eerste push is gedaan (2026-08-06). `main` volgt `origin/main`, dus
`git push` en `git pull` werken daar zonder argumenten. Git-identiteit op
die machine: `blankovertone` / `koenvanbortel@gmail.com`.

Praktisch betekent dat: werk je op de laptop, dan commit je lokaal en gaat
dat via OneDrive naar de trainings-PC, die het vervolgens pusht.

Wil de laptop later zelf kunnen pushen, dan is dat een ed25519-key
genereren en de publieke key in GitHub → Settings → SSH keys zetten.

---

## Wat sluit je uit van de OneDrive-sync?

| Map | Sync? | Waarom |
|---|---|---|
| `.venv` (x64) | ❌ **uitsluiten** | architectuur-specifieke binaries; breekt de andere machine. Met torch+CUDA is dit 2,9 GB |
| `.venv-werk` (ARM64) | ❌ **uitsluiten** | idem |
| `experiments/runs/` | ❌ **uitsluiten van OneDrive**, wél in git | de gewichten staan op de share; wat hier ligt is een paar kB administratie en reist via git |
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

**De gekozen route: beide venvs staan onder hun eigen naam in de projectmap
en zijn per machine uitgesloten van de sync.** `.venv` op de trainings-PC is
een echte map, `.venv-werk` op de laptop een junction naar
`C:\venvs\factosim-werk` — dat verschil doet er voor de uitsluiting niet toe
(zie hieronder). `.venv-werk` is op de trainings-PC niet lokaal aanwezig,
`.venv` hoort dat op de laptop niet te zijn. `experiments/runs/` is ook
uitgesloten.

De valkuil zit in *welke* uitsluiting je gebruikt. De optie *Instellingen →
Account → Mappen kiezen* bepaalt wat er vanuit de cloud naar **deze** PC
gedownload wordt. Dat is precies wat je wil voor de venv van de andere
architectuur — maar vink nooit de venv van de machine waar je op zit uit,
want dan verdwijnt lokaal de map die je nodig hebt.

Kortom, per machine spiegelbeeldig:

| Machine | Houden | Uitsluiten |
|---|---|---|
| Laptop (ARM64) | `.venv-werk` | `.venv`, `experiments/runs/` |
| Trainings-PC (x64) | `.venv` | `.venv-werk`, `experiments/runs/` |

**Vertrouw niet blind op een junction.** Hier stond eerder dat OneDrive
junctions/symlinks niet volgt, dus dat een junction naar `C:\venvs\` de
inhoud buiten de sync houdt. Dat is op 2026-08-05 weerlegd: `.venv-werk` is
op de laptop als junction aangemaakt (`todo.md`), en tóch stond de volledige
inhoud — `pyvenv.cfg`, `site-packages`, ARM64-`python.exe` — op de
trainings-PC. Of de junction niet is aangemaakt zoals bedoeld, of OneDrive
hem wél gevolgd heeft, is niet vastgesteld.

De les is de controle, niet de methode: **kijk na de eerste sync op de
ándere machine of de venv daar staat.** Eén commando:

```powershell
Test-Path ".venv-werk\pyvenv.cfg"   # op de trainings-PC -> moet False zijn
Test-Path ".venv\pyvenv.cfg"        # op de laptop        -> moet False zijn
```

Geeft dat `True`, dan lekt de sync en heb je een venv van de verkeerde
architectuur naast je eigen staan.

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

**Trainings-PC (PC5080) — al opgezet.** Python 3.12.10 x64, dezelfde versie
als de laptop, en `.venv` staat gewoon in de projectmap:

```powershell
.\.venv\Scripts\Activate.ps1
```

Zo is hij opgezet (voor als het ooit opnieuw moet):

```powershell
winget install --id Python.Python.3.12 --source winget --scope user
$py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
& $py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install torch --index-url https://download.pytorch.org/whl/cu130
pip install "tensorboard>=2.17"
```

> ⚠️ **Niet `cu124`**, wat hier eerder stond. De RTX 5080 is Blackwell met
> compute capability 12.0; `sm_120` zit pas in de cu128- en cu130-wheels.
> De cu128-lijn stopt bij torch 2.11, cu130 loopt door. Controleer na
> installatie dat `sm_120` in `torch.cuda.get_arch_list()` staat — niet
> alleen dat `torch.cuda.is_available()` `True` geeft, want dat zegt niets
> over of jouw architectuur meegecompileerd is.

Gemeten na installatie: torch 2.13.0+cu130, `get_device_capability()` →
`(12, 0)`, 39 tests groen, baselines identiek aan `docs/FINDINGS.md`.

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

1. `/session-end` — todo, journal en decisions bijwerken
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

---

## Waar een trainingsresultaat landt

Een run schrijft op **twee plekken**, en dat is bewust (Q12):

| Wat | Waar | Hoe komt het op de andere machine |
|---|---|---|
| `config.json`, `metrics.csv`, `README.md`, `checkpoint.txt` | `experiments/runs/<datum-tijd-task>/` | **git** — klein en gecommit |
| `checkpoint.pt` (de gewichten, ~76 MB) | `\\192.168.0.175\home\sim_telemetry_data\factosim\checkpoints\<zelfde naam>\` | **de share** — beide machines lezen hetzelfde bestand |

De administratie wijst naar de gewichten via `seed<n>/checkpoint.txt`, met
het volledige pad. Warm start volgt die wijzer vanzelf, dus
`--init experiments/runs/<vorige-task>` werkt op elke machine die bij de
share kan.

**Waarom gescheiden.** Eerst stond alles in `experiments/runs/`, en die map
is uitgesloten van de OneDrive-sync én gitignored. Daardoor bestond een
resultaat op precies één machine en in geen enkele backup — ook de
administratie, terwijl die maar een paar kB is. Nu reist het verhaal mee via
git en staan de gewichten op één plek waar beide machines bij kunnen.

**Waarom een share en niet lokaal.** Tot 2026-08-07 landden de gewichten in
`%LOCALAPPDATA%`, en dan bestond een checkpoint alleen op de machine die hem
getraind had. Dat botst met het curriculum: de kern is juist dat B.002 warm
start vanaf B.001, en die twee hoeven niet op dezelfde machine te draaien.

**Buiten het netwerk** — laptop onderweg — geef je een lokale map mee:

```powershell
python scripts/train.py --task B.001 --ckpt-out "$env:LOCALAPPDATA\factosim\checkpoints"
```

`train.py` controleert vóór de training of hij naar de doelmap kan schrijven
en stopt met die hint als dat niet lukt. Dat moet je in seconde één weten, niet
na een uur rekenen bij het eerste `torch.save`.

**Gewichten kwijt is niet erg.** `config.json` bevat de seed, alle
hyperparameters en de commit-hash, dus hertrainen kan altijd. Het kost
rekentijd, geen kennis. Wel eerlijk: bit-identiek is het niet — torch is op
de GPU standaard niet deterministisch.

**De mapnaam begint altijd met datum en tijd** (`2026-08-08-1432-B.004`), ook als je `--name` meegeeft — die wordt de beschrijving erachter. Zonder dat
overschreef een tweede run van dezelfde task op dezelfde dag de checkpoints
van de eerste, terwijl de README bleef staan: nieuwe cijfers onder een oude
conclusie. `train.py` weigert nu ook te schrijven in een bestaande niet-lege
runmap.

### Een run verlengen in plaats van overdoen

Je weet vooraf zelden hoeveel steps een task nodig heeft. `--resume` maakt
een korte verkennende run daarom niet weggegooid werk:

```powershell
python scripts/train.py --task B.003 --total-steps 100000                    # kijken
python scripts/train.py --task B.003 --total-steps 500000 --resume <runmap>  # doorgaan
```

**`--total-steps` is bij een vervolg het TOTAAL**, niet het resterende deel.
Dat is geen kwestie van smaak: `anneal_lr` schaalt op `total_steps`, en zo
krijgt 100k + vervolg naar 500k precies het lr-schema van één run van 500k.
Zonder die afspraak springt de learning rate bij elk vervolg terug omhoog —
en dat schema stuurde op 2026-08-07 vier keer de conclusie (F24).

Wat er meereist: gewichten, **optimizer-state** (Adam's momenten horen bij
hetzelfde probleem) en de step-teller. Een vervolg op een *andere* task is
`--init`, en daar begint de optimizer bewust wél schoon.

**Warm start** volgt de wijzer vanzelf:

```powershell
python scripts/train.py --task B.002 --init experiments/runs/2026-08-07-1432-B.001
```
