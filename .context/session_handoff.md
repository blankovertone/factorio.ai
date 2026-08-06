# SESSION HANDOFF — sim geijkt tegen het echte spel

**Datum:** 2026-08-06 (sessie 4)
**Status:** ✅ Fase 1 — SC1 gehaald, maar op het **oude** formaat
**Volgende actie:** op de trainings-PC de checkpoint-migratie draaien en
verifiëren, daarna SC1 opnieuw meten op v2.

---

## WAAR WE STAAN

De simulator is regel voor regel nagelopen door Koen, die het spel kent. Dat
was de eerste keer dat toetsbaar was óf de versimpelingen kloppen — ze
stonden wel in `ARCHITECTURE.md` §6, maar implementeerder-first.

**Eén nakijkronde leverde op:** twee echte bugs, drie verkeerde constanten,
drie ontbrekende mogelijkheden, en één "versimpeling" die er geen bleek te
zijn. Alles vastgelegd als **N1–N17** in
[`docs/SPELREGELS.md`](../docs/SPELREGELS.md) §10.

Dat document is nu het middelpunt: alle 47 regels in gewone taal, met per
regel een oordeel (✅ / 🔧 / ❌) en een nakijklijst V1–V10.

### Doorgevoerd deze sessie

| Wijziging | Waar | Uit |
|---|---|---|
| Inserter mag niet uit een drill pakken | `sim.py` | N9 |
| Doorlopende belt gaat voor bij samenvloeien | `sim.py` | N11 |
| `furnace_ticks` 32 → 48 | `Config` | N5 |
| `inserter_ticks` 12 → 18 | `Config` | N6 |
| `assembler_ticks` 30 → 15 | `Config` | N8 |
| Richting weg bij furnace/assembler/chest | `env.py` | N14 |
| "Klaar met bouwen" als actie | `env.py` | N16 |
| Beurtnummer als 18e observatiekanaal | `env.py` | N16 |
| Migratie van v1-checkpoints | `train/migrate.py` | DEC-13 |

Actieruimte **3457 → 2162**, observatie **17 → 18**. Testsuite **50 → 86**,
groen.

### Nieuw gereedschap: je kunt nu meekijken

```powershell
python scripts/trace_episode.py                 # t1, scripted agent
python scripts/trace_episode.py --task t3_smelt
python scripts/trace_episode.py --alle-stappen  # elke bouwstap in ASCII
```

Schrijft een schaakbord in de terminal én een zelfstandige HTML naar
`experiments/traces/` (gecommit, dus die reist mee). Beide uit dezelfde
trace, zodat ze niet uiteen kunnen lopen. Cel = `[entiteit][richting][inhoud]`.

---

## 🚨 DIRECT DOEN — trainings-PC

### 1. De migratie is geschreven maar nooit uitgevoerd

De laptop heeft geen torch. De **actie-afbeelding** is volledig getest
(`tests/test_migrate.py`, 8 tests; sterkste invariant: elke v1-actie komt
precies één keer voor). De **gewichtsoperatie** is mechanisch gegeven die
afbeelding, maar niet gedraaid.

```powershell
python -m factosim.train.migrate experiments/runs/2026-08-05-t1_gap/seed0/checkpoint.pt
```

Wat hij doet: het nieuwe obs-kanaal krijgt gewicht nul, de vier
duplicaat-acties per ongerichte plaatsing worden gemiddeld met `+log(4)` op
de bias, en de klaar-actie start op bias −10. De gemigreerde policy hoort
zich daardoor **aanvankelijk identiek** te gedragen.

**Verificatie:** evalueer hem op t1. Blijft `frac_nonzero` ≈ 1,000, dan
klopt de omzetting. Zakt hij in, dan zit de fout in de gewichten en niet in
de map — die is getest.

### 2. SC1 opnieuw meten

Het resultaat van 2026-08-05 staat op een andere actieruimte, observatie én
klok. Als vergelijkingspunt voor fase 2 is het daarmee ongeldig.

```powershell
python scripts/train.py --task t1_gap --seeds 0 1 2 --total-steps 500000
```

Nieuwe vloer om tegen af te zetten: **t1 random 0,540 %** (F3, 40 960
potjes). Was 0,341 %.

---

## HET ZWAARSTE RESULTAAT: t2 heeft geen gradient meer

| taak | v1 | v2 |
|---|---|---|
| `t1_gap` | 0,309 % | **0,540 %** |
| `t2_belt` | 0,016 % | **0 van 40 960** |

t2 heeft drill, inserter en chest voorgebouwd. Random kon daar scoren door
een inserter naast de drill te zetten — `drill → inserter → chest`, drie
tegels. Dat kan in Factorio niet en is terecht weg (N9), maar het was het
enige toeval waar t2 op dreef.

**Gevolg:** warm start vanaf t1 is op t2 geen versnelling meer maar een
**voorwaarde**. t1 is nu de enige taak in het curriculum waar random signaal
geeft. Dat scherpt DEC-01 aan.

---

## OOK NOG OPEN

- **§9 van SPELREGELS (V1–V10) is nog niet nagekeken.** Dat is de
  risicorangschikking van alle versimpelingen, en die bepaalt de volgorde
  van fase 3 en 4. De enige onafgemaakte helft van de nakijkronde.
- **Q10 — entiteitsgroottes.** Flink aangescherpt: één actie plaatst de hele
  footprint (dus de actieruimte groeit niet), de plaatsingsregel wordt "alle
  footprint-tegels vrij + minstens één hoek op erts", en het ertsveld moet
  mee naar 3×3. **Lost F5.2 niet op** — de gratis tweede drill is een
  kostenprobleem (V2), geen geometrieprobleem.
- **`illegal_penalty` blijft 0,05** tot de nieuwe `illegal_rate` gemeten is.
  F10 laat zien dat de boete verwaarloosbaar is (0,2 % van de beloning),
  maar dat de hoge illegal_rate waarschijnlijk een agent is die zijn zet
  herhaalt omdat hij niet kon zeggen dat hij klaar was. Die actie bestaat
  nu wel — eerst meten wat er overblijft.
- **Assembler uit de scope?** Voorstel van Koen. Hij wordt door geen enkele
  taak gebruikt (N8) maar kost wel actieruimte en een observatiekanaal.
- **Runmappen kunnen elkaar overschrijven.** `train.py:142` bouwt de naam
  als `<datum>-<taak>` zonder tijd. Voorstel: `%Y-%m-%d-%H%M`, en weigeren
  te schrijven in een bestaande niet-lege runmap.
- **Q9 — coördinaat of concept?** Het gat zit altijd op (7,5). Vraagt een
  checkpoint, dus trainings-PC. Doe dit ná de migratie, met een v2-run.
- **Q12 — administratie synct niet mee.** `experiments/runs/` staat buiten
  de sync én in `.gitignore`. `experiments/traces/` is bewust wél gecommit.
- **PC-cijfers voor F2/F6/F7** — die zijn nog van de laptop.

---

## TECHNISCHE CONTEXT

- **Trainings-PC:** x64, RTX 5080, `.venv` in de projectmap
- **Laptop:** ARM64 Snapdragon, `.venv-werk`, geen CUDA en **geen torch**
- Nooit tegelijk op beide machines werken; OneDrive laten uitsyncen vóór git
- Pushen kan alleen vanaf de trainings-PC (de SSH-key staat daar)

```powershell
.\.venv\Scripts\Activate.ps1          # laptop: .\.venv-werk\Scripts\Activate.ps1

python scripts/demo.py                 # sanity check -> 23 platen
python -m pytest                       # 86 invarianten
python scripts/trace_episode.py        # kijken wat er gebouwd wordt
python scripts/baselines.py            # t1 0,39 % · t2/t3/t4 nul
```

---

## LEESVOLGORDE VOLGENDE SESSIE

1. [`docs/SPELREGELS.md`](../docs/SPELREGELS.md) §10 — wat er is nagekeken
   en waarom
2. [`docs/FINDINGS.md`](../docs/FINDINGS.md) F9 en F10 — de ijking en de
   boete-analyse
3. [`decisions.md`](decisions.md) DEC-12 t/m DEC-14
4. Dit bestand, kop "DIRECT DOEN"

---

**Handoff compleet.** Niets gecommit — de werkkopie bevat zowel deze sessie
als de administratie van sessie 3.
