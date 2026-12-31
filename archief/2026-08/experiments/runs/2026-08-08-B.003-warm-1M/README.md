# B.003 — PPO

**Hypothese:** <één zin, falsifieerbaar, met een getal>

**Baseline:** random frac_nonzero 0.0139,
scripted (bovengrens) 1.0000

**Opzet:** 3 seeds [0, 1, 2], 512 envs,
1,000,000 env-steps per seed. Hyperparameters in `config.json`.

**Uitkomst:** frac_nonzero 0.2380 ± 0.0191

**Conclusie:** <bevestigd of verworpen, en wat de volgende vraag is>

**Vervolg:** regel in `docs/FINDINGS.md` §F5, entry in `.context/JOURNAL.md`.
