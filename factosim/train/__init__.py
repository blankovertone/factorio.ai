"""Trainingsloop.

Nog leeg -- zie docs/ROADMAP.md fase 1 en .context/todo.md prioriteit 2.

Ontwerpnotities voor wie hier begint:

* `FactoEnv` is al batched. Er komt dus GEEN `SubprocVecEnv` of
  `VecEnvWrapper` omheen: de rollout-buffer indexeert direct op de
  N-dimensie die de env al teruggeeft.
* De observatie is al `(N, C, H, W)` float32 -- rechtstreeks bruikbaar als
  CNN-input, geen permute of reshape nodig.
* Twee conv-lagen zijn genoeg voor 12x12. Groter netwerk is niet het
  probleem; het exploratieprobleem is dat wel (zie F3).
* De actieruimte is nu een enkele softmax over 1 + H*W*6*4 acties. Dat
  werkt, maar de gefactoriseerde head (aparte outputs voor cel / type /
  richting) staat in fase 2 en leert naar verwachting veel sneller.
* Log `frac_nonzero`, niet alleen `mean_reward`: bij een reward die meestal
  nul is zegt het gemiddelde weinig over of er iets geleerd wordt.

Procedure voor een run: .claude/skills/rl-experiment/SKILL.md
"""
