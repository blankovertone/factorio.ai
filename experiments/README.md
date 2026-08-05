# Experimenten

Eén map per experiment: `YYYY-MM-DD-korte-slug/`.

```
2026-08-12-t1-first-ppo/
├── README.md      <- hypothese, baseline, uitkomst, conclusie
├── config.json    <- alle hyperparameters, seeds, env-config, git-hash
├── metrics.csv    <- per iteratie: step, mean_reward, frac_nonzero, entropy, ...
└── notes.md       <- observaties tijdens de run
```

`runs/` (checkpoints, tensorboard-logs) is gitignored — die zijn groot en
reproduceerbaar uit `config.json`.

**Procedure:** [`.claude/skills/rl-experiment/SKILL.md`](../.claude/skills/rl-experiment/SKILL.md)
of `/experiment <beschrijving>`.

**Samenvattingen** van afgeronde experimenten gaan naar
[`docs/FINDINGS.md`](../docs/FINDINGS.md) §F5 — dat is de plek waar je
resultaten terugzoekt, niet deze map.

---

## Regels

1. Hypothese eerst, code daarna
2. Altijd een baseline om tegen af te zetten
3. Eén variabele per experiment
4. Minstens 3 seeds
5. Negatieve resultaten worden net zo goed opgeschreven — anders herhaal je ze

---

## Index

| Datum | Experiment | Taak | Uitkomst |
|---|---|---|---|
| — | *nog geen* | — | — |
