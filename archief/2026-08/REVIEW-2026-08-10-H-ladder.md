# Review — testopzet en code van de H-ladder

**Datum:** 2026-08-10 · **Aanleiding:** na het H-weekend keerde één
windrichting/bocht-patroon niet terug, koud noch warm (F51). Vraag van Koen:
testen we op de juiste manier, klopt de code, moeten we meer of anders testen?

**Status van dit document:** review + twee nieuwe metingen. Alles met een
getal erbij is gemeten op 2026-08-10; alles zonder is expliciet als hypothese
gemarkeerd. Nog niets van dit document staat in `docs/FINDINGS.md`.

---

## 0. Conclusie in vier regels

1. De opzet is in de kern goed en de PPO-implementatie is correct op de
   plekken die meestal stilletjes stukgaan.
2. De ontbrekende bochten zijn **geen taakprobleem** — gemeten en uitgesloten
   (§1).
3. Er zitten **drie meetfouten en één architectuurfout** in die samen het
   beeld van F51 verklaren (§2).
4. De goedkoopste volgende stap is geen trainingsrun maar een **BC-probe**,
   die scheidt of het exploratie of representatie is (§4).

---

## 1. Twee nieuwe metingen

Gedraaid op `H.001`, 512 envs × 40 episodes = **20 480 werelden per
conditie**, flags `dyn_masker + frontier + instroom + klaar_bonus 3.0`,
seed 0. Scripts in appendix A.

### 1.1 De random vloer is vlak over alle twaalf patronen

| | offset −1 | offset 0 | offset +1 | rij |
|---|---|---|---|---|
| noord | 5,35 % | 7,86 % | 5,39 % | 6,25 % |
| oost | 6,07 % | 9,96 % | 5,87 % | 7,30 % |
| zuid | 5,59 % | 8,72 % | 4,88 % | 6,40 % |
| west | 6,34 % | 8,84 % | 6,82 % | 7,34 % |
| **kolom** | **5,84 %** | **8,83 %** | **5,75 %** | **6,83 %** |

`ScriptedAgent` haalt **100,00 % op alle twaalf** patronen (1 597–1 795
werelden per cel).

> **Het openstaande todo-punt *"is de noordbocht wel even bereikbaar?"* is
> hiermee beantwoord: ja.** De spreiding tussen patronen is 5,35 %–9,96 %,
> en de bochten liggen onderling binnen 1,5 procentpunt. Er is geen patroon
> dat structureel moeilijker te raken is. **Het is een leerprobleem, geen
> bereikbaarheidsprobleem.**

Ter controle: het totaal 6,83 % komt overeen met de vloer 0,0647 die in de
`config.json` van de H-runs staat.

### 1.2 H.001 is een beslisboom van diepte 4 zonder herstel

Aantal geldige **bouw**acties per beurt (noop/klaar niet meegeteld):

| beurt | gem. bouwacties (random) | % werelden met 0 acties | idem, scripted |
|---|---|---|---|
| 0 | 4,00 | 0,00 % | 0,00 % |
| 1 | 3,10 | 22,41 % | 0,00 % |
| 2 | 2,38 | 40,58 % | 0,00 % |
| 3 | 1,60 | 60,00 % | 33,94 % |
| 4 | 1,08 | 73,11 % | 100,00 % |
| 5 | 0,72 | 82,10 % | 100,00 % |
| 6 | 0,47 | 88,33 % | 100,00 % |
| 7 | 0,30 | 92,46 % | 100,00 % |

Random: 92,46 % van de werelden heeft ooit 0 bouwacties, en **87,05 % daarvan
zonder ooit iets geproduceerd te hebben** — dat is doodgelopen, niet klaar.
Scripted: 100 % raakt op 0 acties, maar 100 % daarvan heeft geproduceerd.

Wie op beurt 1 al vastloopt scoort in **0,00 %** van de gevallen; op beurt 2
ook 0,00 %; op beurt 3 nog 3,57 %.

**Wat dit betekent voor de opzet:**

- Er zijn **exact 4 bouwacties per beurt**: de kop van de keten × vier
  richtingen. De 2 162 logits zijn daarmee functioneel een keuze uit vier.
- Met `instroom` aan en `fast_replace` uit is een verkeerd gedraaide belt
  **onomkeerbaar**. De kop schuift mee tot hij tegen de rand of iets bezets
  loopt, en dan is de episode voorbij ongeacht hoeveel beurten er over zijn.
- De hele task is dus: kies de juiste weg in een 4-aire boom van diepte 4
  (4⁴ = 256 paden), met de beloning uitsluitend aan het eind.

> **Dit is precies het regime waarin een policy met lage entropie een
> niet-gevonden patroon nooit meer vindt.** Hij herhaalt dezelfde vier zetten,
> krijgt elke keer nul, en binnen dat patroon is er geen enkel signaal dat
> het ene falen van het andere onderscheidt. Dat is het mechanisme achter
> "één richting die niet terugkomt, koud noch warm".

---

## 2. Wat er in de code fout of riskant is

### 2.1 🚨 De actor is blind — en dat is al eerder gemeten (F43)

Elke G- en H-run draaide met `head_dilations: []`. Geverifieerd in de
`config.json` van `2026-08-09-1842-G003-warm`, `2026-08-09-1941-H001-koud`
en `2026-08-09-2101-H001-koud-6M`.

Zonder dilations is het receptieve veld van één actie-logit 7 tegels breed,
dus `bereik() = 3` tegels naar één kant (`factosim/train/ppo.py:160`).

**F43 mat wat dat doet:** conv-head zonder dilations op C.002, per verticale
afstand drill–kist: 100,0 % bij rijverschil 0 en 1, en **exact 0,0 % bij
rijverschil 2 en 3**. Een muur, geen helling.

De vlag bestaat (`scripts/train.py:335`, `--head-dilations 2 4`, brengt het
receptieve veld op 19 en dekt daarmee 12×12) en is in geen enkele G- of
H-run gebruikt.

> **Voorspelling (hypothese, vooraf vastgelegd): H.002 met offset −2…+2 loopt
> tegen een muur die architectureel is en niet met budget of seeds op te
> lossen.** Offset ±2 is precies het rijverschil waar F43 0,0 % mat. Dit is
> de goedkoopste toetsbare hypothese die er nu ligt.

Voor H.001 zelf is het beeld minder scherp: offset ±1 is het rijverschil
waar F43 nog 100 % haalde. Dat het toch aannemelijk meespeelt: het verklaart
mechanisch waarom "rechtdoor" de enige leerbare regel was op de hele
G-ladder — bij afstand 6 ligt de kist acht tegels van de drill-uitvoer en is
hij voor de actor-logit domweg onzichtbaar tot de keten dichtbij komt.

### 2.2 De entropie-metriek vergelijkt appels met peren

Met `instroom` heeft een beurt óf 4 bouwacties + noop + klaar (max entropie
ln 6 = 1,79 nats), óf 0 bouwacties (alleen noop + klaar, max ln 2 = 0,69).
De gelogde `entropy` in `ppo.py:421` is het gemiddelde over die mengeling, en
**de mengverhouding hangt af van hoe snel de policy klaar of dood is** — zie
de tabel in §1.2, waar het aandeel nul-actie-beurten van 0 % naar 92 % loopt.

"Warm 0,18 tegen koud 0,51" (F51) is daarmee geen schone vergelijking, en de
vuistregel "onder ~0,1 is de seed verloren" (H-LADDER.md §6.3) is
schaalafhankelijk.

**Fix:** log `H / ln(n_geldig)` naast de ruwe entropie.

**Kanttekening die de conclusie redt:** koud lost méér werelden op en heeft
dus méér vroeg-afgelopen beurten, wat de entropie juist zou drukken. Het
gemeten verschil loopt de andere kant op, dus de kwalitatieve conclusie van
F51 overleeft — alleen de getallen zijn niet vergelijkbaar zoals ze staan.

### 2.3 `frac_nonzero` is gesampled in de log, greedy in de tabellen

`ppo.py:352` logt `frac_nonzero` uit de rollout, dus met **gesamplede**
acties. De patroontabellen in F51 zijn **greedy** op 2 048 werelden. In de
6M-koud-run scheelt dat 5 procentpunt: sampled 0,6926 tegen greedy 0,7456.

In F51 staan beide door elkaar in één conclusie. Kies er één per vergelijking.

**Kanttekening:** sampling straft een policy met hoge entropie zwaarder, dus
dit werkt in het voordeel van warm — en warm verloor alsnog. Conclusie
overleeft, meting is onzuiver.

### 2.4 Te weinig gradient-stappen, en dat is bijna gratis op te lossen

`T = build_steps = 8`, `N = 512` → batch 4 096 → 244 iteraties per 1M
env-steps → **3 904 gradient-stappen** (`update_epochs 4 × num_minibatches 4`).

F45 diagnosticeerde dit als "te kort" en loste het op met méér env-steps.
Maar F2 zegt dat de doorvoer vlak is vanaf 64 envs (0,20 M ticks/s bij 64,
0,28 M bij 256–1024). Met `n_envs 128`:

| | nu (512) | voorstel (128) |
|---|---|---|
| batch | 4 096 | 1 024 |
| minibatch | 1 024 | 256 |
| iteraties per 1M steps | 244 | **976** |
| gradient-stappen per 1M | 3 904 | **15 616** |

Vier keer zoveel updates op dezelfde env-steps, voor naar schatting 10–15 %
meer wandtijd (te meten, niet aangenomen). Batch 1 024 / minibatch 256 is
precies de schaal waarop CleanRL Atari draait.

### 2.5 Budget 8 voor een taak van 4 zetten

`ScriptedAgent` is op beurt 3 of 4 klaar (§1.2). De overige beurten leveren
alleen noop/klaar-beslissingen op en verdunnen elke batch. Voorstel: budget
`min_zetten + 1` in plaats van 2× de Manhattan-afstand.

### 2.6 `illegal_rate` is een dode metriek geworden

Met `dyn_masker` aan ís het masker de plaatsingsregel: 0,0000 in de 6M-run.
Hij staat nog in de log en in `rl-experiment/SKILL.md` §5 als vroege
waarschuwing, maar kan niets meer waarschuwen.

### 2.7 De `--resume`/lr-anneal-verwarring

`ppo.py:318` rekent `gedaan = global_step / cfg.total_steps`. Bij een resume
naar een hoger totaal springt de lr terug omhoog. Dat staat al genoteerd in
F51 §Voorbehouden, maar het betekent concreet dat **de vergelijking
koud-6M tegen warm-5M niet één variabele is**. Beide takken zijn via
verschillende resume-routes gelopen.

### 2.8 Wat wél goed staat

Nagekeken en correct — dit zijn de plekken waar een PPO-implementatie
meestal stilletjes stukgaat:

| | waar |
|---|---|
| masker identiek in rollout én update (anders slaat de log-prob-ratio nergens op) | `ppo.py:298, 331-334, 398` |
| dynamisch masker gaat mee de rollout-buffer in | `ppo.py:301-302, 385` |
| `finfo.min` in plaats van `-inf` (geen NaN in de entropie) | `ppo.py:201-214` |
| NOOP en KLAAR altijd geldig, dus nooit een lege verdeling | `env.py:214-215` |
| GAE-bootstrap en done-afhandeling | `ppo.py:365-377` |
| warm start neemt alleen gewichten mee, niet Adam's momenten | `ppo.py:266-268, 285` |
| actievolgorde van de conv-head, met test | `ppo.py:170-198` |
| vloer en plafond gemeten in dezelfde env als de policy | `train.py:80-100` |
| werelden worden per reset opnieuw getrokken, geen vaste dataset | `tasks.py:49` |

---

## 3. Wat de literatuur zegt over deze opzet

Bronnen onderaan. Kort per punt:

- **Warm start als last is verwacht gedrag, geen anomalie.** Entropy collapse
  bij het fine-tunen van een geconvergeerde policy is uitgebreid
  gedocumenteerd; de G.003-policy komt binnen op entropie 0,04. De
  standaardremedies zijn een adaptieve entropie-coëfficiënt met een *target
  entropy*, en **shrink-and-perturb** (θ ← αθ + (1−α)·θ_init) in plaats van
  een kale `load_state_dict`. Het plasticiteitsoverzicht zet daarnaast
  LayerNorm en weight decay bovenaan — die werken volgens die survey
  consistenter dan de speciaal voor plasticiteit ontworpen trucs.
- **"Eén windrichting valt weg" is het leerboekvoorbeeld van een
  niet-equivariant netwerk op een rotatiesymmetrische taak.** De afwijzing in
  H-LADDER.md §7.2 ("seed 1 leerde alle vier, dus de capaciteit is er")
  verwart *capaciteit* met *betrouwbaarheid*. Equivariantie koppelt de
  gradiënt over de vier oriëntaties, waardoor je er per constructie geen kunt
  verliezen — precies het faalpatroon van F49 en F51. De 15 actiekanalen
  (3 gerichte types × 4 richtingen + 3 ongerichte) zijn exact een reguliere
  representatie van C4; dat past ongewoon netjes op een C4-equivariante conv.
- **Aantal seeds:** met een per-patroon bijna binaire uitkomst is 1–3 seeds
  statistisch niets. De standaard is IQM + stratified bootstrap CI over
  ≥5–10 runs (rliable). Dit bevestigt F49 en maakt het scherper.
- **Massale parallellisatie helpt on-policy RL niet:** extra envs leveren
  redundante data omdat de diversiteit door de policy zelf begrensd is.
  Steunt §2.4.
- **Gemengd trainen verslaat een strikt sequentiële ladder.** Makkelijke
  tasks blijven meemengen voorkomt precies het afleren dat H.001 laat zien.
  Dat gebeurt al bínnen H.001 (offset 0 in de mix, H-LADDER.md §5), maar niet
  tússen de tredes.

---

## 4. Voorstel, in volgorde

| # | wat | waarom eerst |
|---|---|---|
| 1 | **BC-probe met `ScriptedAgent`** — supervised trainen op scripted-trajecten van alle 12 patronen | Scheidt exploratie van representatie. 100 % → het is exploratie en de architectuurpunten zijn secundair. Niet 100 % → meer PPO-budget is weggegooid. Kost minuten, geen trainingsrun |
| 2 | **`--head-dilations 2 4`**, één run op H.001 tegen de bestaande | Toetst §2.1. Móét gebeuren vóór H.002 |
| 3 | **`n_envs 128`, `budget 5`**, één run tegen dezelfde baseline | 4× de gradient-stappen voor ~dezelfde wandtijd (§2.4, §2.5) |
| 4 | **Canonicaliseren** (roteer de obs zodat de drill oost wijst, roteer de actie terug), met een round-trip-test die de inverse bewijst | 12 patronen worden 3. Werkt alleen zolang er één keten per bord is; C4-equivariante convs zijn de duurzame versie |
| 5 | **Warm start herzien**: shrink-and-perturb of de actor-head-logits herschalen, plus een entropie-vloer | Richt zich direct op het mechanisme van F51 |
| 6 | **Pas dán meer seeds**, met per-patroon-uitsplitsing en bootstrap-CI | Meer seeds op de huidige opzet meten de ruis nauwkeuriger, niet het effect |

Losse fixes die overal doorwerken en los van deze volgorde kunnen:
genormaliseerde entropie loggen (§2.2), één van sampled/greedy kiezen per
vergelijking (§2.3), en de lr-anneal losmaken van `total_steps` bij resumes
(§2.7).

---

## 5. Open vragen voor Koen

1. Metingen uit §1 als nieuwe F-bevinding in `docs/FINDINGS.md` vastleggen, en
   de scripts uit appendix A in `scripts/` zetten?
2. Beginnen met de BC-probe (voorstel 1) of met `--head-dilations 2 4`
   (voorstel 2)? Mijn voorkeur is 1 — die bepaalt of 4 en 5 überhaupt nodig
   zijn.
3. Akkoord dat H.002 wacht tot het receptieve veld gerepareerd is?
4. Canonicalisatie of C4-equivariantie — of eerst alleen meten hoe groot het
   effect is met rotatie-augmentatie?

---

## Appendix A — de scripts

Beide draaien met `PYTHONPATH` op de projectroot, tegen `.venv-werk`
(`.venv` in de root is stuk: hij wijst naar een Python die er niet meer is,
`C:\Users\koenv\AppData\Local\Programs\Python\Python312\python.exe`).

### A.1 Vloer en plafond per patroon

```python
"""Random vloer en scripted plafond per patroon (richting x offset) op H.001,
plus hoeveel acties het masker per beurt overlaat."""
import sys
from pathlib import Path
import numpy as np

for p in Path(__file__).resolve().parents:
    if (p / "factosim").is_dir():
        sys.path.insert(0, str(p)); break

from factosim import Config
from factosim.tasks import make, ORE_PATCH
from factosim.agents import RandomAgent, ScriptedAgent

RICHTING = ["noord", "oost", "zuid", "west"]
FLAGS = dict(dyn_masker=True, frontier=True, instroom=True, klaar_bonus=3.0)


def mk(seed):
    return make("H.001", Config(n_envs=512, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=seed), **FLAGS)


def per_patroon(agent_fn, episodes, seed, tel_acties=False):
    env = mk(seed)
    agent = agent_fn(env)
    goed = np.zeros((4, 3), np.int64)
    totaal = np.zeros((4, 3), np.int64)
    n_geldig = []
    for _ in range(episodes):
        obs = env.reset()
        d, off = env.richting.copy(), env.offset.copy()
        info = None
        for _ in range(env.build_steps):
            if tel_acties:
                # NOOP en KLAAR staan altijd aan; die tellen niet als keuze
                n_geldig.append(
                    env.geldige_acties().sum(axis=1).astype(np.float64) - 2)
            obs, _, _, info = env.step(agent.act(obs))
        scoort = info["produced"] > 0
        for r in range(4):
            for i, o in enumerate((-1, 0, 1)):
                k = (d == r) & (off == o)
                totaal[r, i] += int(k.sum())
                goed[r, i] += int((k & scoort).sum())
    return goed, totaal, (np.concatenate(n_geldig) if n_geldig else None)


def tabel(titel, goed, totaal):
    print(f"\n{titel}")
    print("          off -1     off 0     off +1    |  rij")
    for r in range(4):
        cellen = []
        for i in range(3):
            t = totaal[r, i]
            cellen.append(f"{goed[r, i] / t * 100:6.2f}% ({t:4d})"
                          if t else "     n/a  ")
        rij = goed[r].sum() / max(totaal[r].sum(), 1) * 100
        print(f"{RICHTING[r]:6s}  " + "  ".join(cellen) + f" | {rij:6.2f}%")
    kol = goed.sum(0) / np.maximum(totaal.sum(0), 1) * 100
    print("kolom   " + "  ".join(f"{v:6.2f}%      " for v in kol) +
          f" | {goed.sum() / totaal.sum() * 100:6.2f}%")


if __name__ == "__main__":
    eps = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    print(f"H.001 · 512 envs x {eps} episodes = {512 * eps} werelden/conditie")
    g, t, nact = per_patroon(lambda e: RandomAgent(e, seed=0), eps, seed=0,
                             tel_acties=True)
    tabel("RANDOM VLOER per patroon", g, t)
    g2, t2, _ = per_patroon(ScriptedAgent, eps, seed=0)
    tabel("SCRIPTED PLAFOND per patroon", g2, t2)
    print(f"\nGELDIGE ACTIES PER BEURT (excl. noop/klaar), "
          f"over {len(nact)} beurt-werelden")
    print(f"  gemiddeld {nact.mean():.2f} · mediaan {np.median(nact):.0f} · "
          f"min {nact.min():.0f} · max {nact.max():.0f}")
```

### A.2 Doodlopende werelden per beurt

```python
"""Hoe vaak loopt een H.001-wereld dood, en op welke beurt?

Scheidt "klaar" (keten af) van "dood" (niets meer te doen, niets
geproduceerd)."""
import sys
from pathlib import Path
import numpy as np

for p in Path(__file__).resolve().parents:
    if (p / "factosim").is_dir():
        sys.path.insert(0, str(p)); break

from factosim import Config
from factosim.tasks import make, ORE_PATCH
from factosim.agents import RandomAgent, ScriptedAgent

FLAGS = dict(dyn_masker=True, frontier=True, instroom=True, klaar_bonus=3.0)


def meet(agent_fn, episodes=40, seed=0):
    env = make("H.001", Config(n_envs=512, height=12, width=12,
                               ore_patch=ORE_PATCH, seed=seed), **FLAGS)
    agent = agent_fn(env)
    T = env.build_steps
    n_per_beurt = np.zeros((T, 2))          # [som, aantal]
    nul_per_beurt = np.zeros(T)
    eerste_nul, scoorde = [], []            # eerste beurt met 0 bouwacties
    for _ in range(episodes):
        obs = env.reset()
        eerste = np.full(env.sim.N, -1, np.int64)
        info = None
        for t in range(T):
            n = env.geldige_acties().sum(axis=1) - 2      # noop/klaar eraf
            n_per_beurt[t, 0] += n.sum(); n_per_beurt[t, 1] += len(n)
            nul_per_beurt[t] += (n == 0).sum()
            eerste[(n == 0) & (eerste < 0)] = t
            obs, _, _, info = env.step(agent.act(obs))
        eerste_nul.append(eerste)
        scoorde.append(info["produced"] > 0)
    return (n_per_beurt, nul_per_beurt / (episodes * 512),
            np.concatenate(eerste_nul), np.concatenate(scoorde), T)


def rapport(naam, agent_fn):
    n_pb, nul, eerste, scoorde, T = meet(agent_fn)
    print(f"\n=== {naam} ===")
    print("beurt  gem. bouwacties   % werelden met 0 acties")
    for t in range(T):
        print(f"  {t}      {n_pb[t,0]/n_pb[t,1]:5.2f}            {nul[t]*100:6.2f}%")
    dood = (eerste >= 0) & ~scoorde
    print(f"frac_nonzero: {scoorde.mean()*100:.2f}%")
    print(f"ooit 0 acties: {(eerste>=0).mean()*100:.2f}%")
    print(f"  waarvan zonder productie (= doodgelopen): {dood.mean()*100:.2f}%")
    for t in range(T):
        k = eerste == t
        if k.sum():
            print(f"  eerste keer 0 op beurt {t}: {k.mean()*100:5.2f}% van de "
                  f"werelden, daarvan scoorde {scoorde[k].mean()*100:5.2f}%")


if __name__ == "__main__":
    rapport("RANDOM", lambda e: RandomAgent(e, seed=0))
    rapport("SCRIPTED", ScriptedAgent)
```

---

## Appendix B — bronnen

- [Understanding and Preventing Entropy Collapse in RLVR](https://arxiv.org/html/2605.11491)
- [Delve into PPO: Implementation Matters for Stable RLHF](https://openreview.net/pdf?id=rxEmiOEIFL)
- [Plasticity Loss in Deep RL: A Survey](https://arxiv.org/html/2411.04832v3)
- [A Study of Plasticity Loss in On-Policy Deep RL](https://arxiv.org/pdf/2405.19153)
- [Equivariant Q-Learning in Spatial Action Spaces](https://arxiv.org/pdf/2110.15443)
- [SO(2)-Equivariant Reinforcement Learning](https://www.researchgate.net/publication/359129970_SO2-Equivariant_Reinforcement_Learning)
- [Group Equivariant Deep Reinforcement Learning](https://arxiv.org/pdf/2007.03437)
- [Deep RL at the Edge of the Statistical Precipice](https://arxiv.org/pdf/2108.13264) · [rliable](https://github.com/google-research/rliable)
- [The Trade-off Between Parallel Environments and Steps in PPO](https://iclr-blogposts.github.io/2026/blog/2026/ppo-batch-size/)
- [SAPG: Split and Aggregate Policy Gradients](https://arxiv.org/html/2407.20230)
- [Curriculum Learning for RL Domains: A Framework and Survey](https://arxiv.org/abs/2003.04960)
- [Prioritized Level Replay](https://arxiv.org/abs/2010.03934)
- [Reset & Distill: Overcoming Negative Transfer in Continual RL](https://arxiv.org/pdf/2403.05066)
- [Overcoming Exploration in RL with Demonstrations](https://arxiv.org/pdf/1709.10089)
