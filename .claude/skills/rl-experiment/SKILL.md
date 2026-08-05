---
name: rl-experiment
description: Een RL-experiment opzetten, draaien en rapporteren in dit project — trainingsruns, hyperparameters, reward-shaping, curriculum-transfer. Gebruik dit voor je een training start of als een run niet leert.
---

# RL-experimenten in dit project

RL faalt stil. Een run die niets leert ziet er hetzelfde uit als een run
met een bug in de actie-decodering. Deze procedure bestaat om dat verschil
zichtbaar te maken.

## 1. Hypothese

Eén zin, falsifieerbaar, met een getal.

- ❌ "Kijken of een grotere batch beter werkt"
- ✅ "n_envs 512→2048 verhoogt frac_nonzero op t1 na 2M steps van X naar >1,5·X"

Kun je hem niet zo formuleren, dan weet je nog niet wat je meet. Dat is
prima — maar dan is de volgende stap een verkennende run die je expliciet
als verkennend labelt, niet een experiment waar je later conclusies uit trekt.

## 2. Baseline

Elk resultaat heeft een vergelijkingspunt. Beschikbaar:

| Baseline | Waar | Wanneer |
|---|---|---|
| Random | `docs/FINDINGS.md` F3 | altijd de vloer |
| Scripted oplosser | `factosim/agents/scripted.py` | bovengrens voor t1/t2 |
| Vorige run | `experiments/` | bij een hyperparameter-wijziging |

Zonder baseline: niet draaien.

## 3. Eén variabele

Twee wijzigingen tegelijk = geen conclusie, ook niet als het beter werd.
Dit is de meest gemaakte fout. Als je twee dingen wil veranderen: twee runs.

## 4. Opzetten

```
experiments/2026-08-12-t1-first-ppo/
├── README.md      <- hypothese, baseline, uitkomst, conclusie
├── config.json    <- alle hyperparameters, seeds, env-config, git-hash
├── metrics.csv    <- per iteratie: step, reward, frac_nonzero, entropy, ...
└── notes.md       <- observaties tijdens de run
```

`config.json` moet compleet genoeg zijn om de run opnieuw te draaien zonder
in de code te kijken. Inclusief `Config`-velden — de env-parameters zijn
net zo goed hyperparameters.

## 5. Draaien

- Minstens **3 seeds**. Eén seed is een anekdote; RL-variantie tussen seeds
  is vaak groter dan het effect dat je meet.
- Log per iteratie minstens: `mean_reward`, `frac_nonzero`, `entropy`,
  `illegal_rate`, `value_loss`, `approx_kl`.
- `frac_nonzero` (fractie envs die überhaupt scoort) is hier de belangrijkste
  metriek — bij een reward die meestal nul is zegt `mean_reward` weinig.
- `illegal_rate` is je vroege waarschuwing: blijft die hoog, dan leert de
  policy de plaatsingsregels niet en is de rest ruis.

## 6. Als het niet leert — in deze volgorde

Ga **niet** eerst aan de learning rate zitten. Loop dit af:

1. **Is de reward niet-nul voor random?** Zo niet: geen gradient, geen
   hyperparameter helpt. Terug naar een makkelijkere taak. Zie F3.
2. **Kan een mens het?** Bouw de oplossing handmatig met `sim.place()` en
   render. Geen reward → de env is stuk, niet de agent. (Voor t1 ligt dit
   al vast in `tests/test_env.py::test_t1_wordt_opgelost_door_het_gat_te_dichten`.)
3. **Klopt `decode()`?** Test dat encoding→decoding de identiteit is. Een
   off-by-one hier laat alles stil falen.
4. **Klopt de obs?** Print een obs-tensor voor een bekende layout en
   controleer de kanalen tegen `docs/ARCHITECTURE.md` §4.
5. **Stort de entropy in?** Te snel deterministisch worden = te vroeg
   vastlopen in "niets doen", wat op t1 een lokaal optimum is.
6. **Pas dan** hyperparameters.

Stap 1 t/m 4 kosten samen minder tijd dan één mislukte run — en 1, 3 en 4
zijn grotendeels al door `python -m pytest` afgedekt. Draai die eerst.

## 7. Rapporteren

Ook — juist — als de hypothese sneuvelt.

- Regel in `docs/FINDINGS.md` §F5
- Entry in `.context/JOURNAL.md`
- Conclusie in `experiments/<run>/README.md`: hypothese bevestigd of
  verworpen, en wat de volgende vraag is
- Was het een structurele keuze? Dan een `DEC-xx` in `.context/decisions.md`

Een negatief resultaat dat je niet opschrijft ga je over drie weken
herhalen.

## Projectspecifieke valkuilen

- **Curriculum-transfer:** verandert de actieruimte tussen taken van vorm,
  dan kun je de action-head niet laden. Sla encoder en head apart op.
- **Grid-grootte:** `n_actions` hangt van H×W af. Een checkpoint van 12×12
  past niet op 16×16 zonder gefactoriseerde head.
- **`settle_ticks`:** een keten die pas bij de laatste bouwstap af komt
  moet nog kunnen produceren. Te laag zetten straft late oplossingen af en
  dat lijkt op "leert niet".
- **`first_item_bonus`:** dit is het signaal dat "werkende keten" beloont,
  los van doorvoer. Weghalen maakt t1 waarschijnlijk onleerbaar — meet dat
  voor je eraan draait.
- **Doorvoer:** ~0,26M env-ticks/s op deze machine. Een run van 10M
  env-steps × 40 ticks/step is uren. Reken het vooraf uit.
