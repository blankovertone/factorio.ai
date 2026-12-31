"""Trainingsloop.

`ppo.py` implementeert fase 1; draaien doe je via `scripts/train.py`.

De ontwerpnotities hieronder zijn de uitgangspunten waarop die code gebouwd
is -- ze staan er nog omdat ze bij fase 2 opnieuw gelden:

* `FactoEnv` is al batched. Er komt dus GEEN `SubprocVecEnv` of
  `VecEnvWrapper` omheen: de rollout-buffer indexeert direct op de
  N-dimensie die de env al teruggeeft.
* De observatie is al `(N, C, H, W)` float32 -- rechtstreeks bruikbaar als
  CNN-input, geen permute of reshape nodig.
* Twee conv-lagen zijn genoeg voor 12x12. Groter netwerk is niet het
  probleem; het exploratieprobleem is dat wel (zie F3).
* De actieruimte is een enkele softmax over `env.n_actions` (2162 voor
  12x12, formaat v2). Dat werkt, maar de gefactoriseerde head (aparte
  outputs voor cel / type / richting) staat in fase 2 en leert naar
  verwachting veel sneller.
* Log `frac_nonzero`, niet alleen `mean_reward`: bij een reward die meestal
  nul is zegt het gemiddelde weinig over of er iets geleerd wordt.

Procedure voor een run: .claude/skills/rl-experiment/SKILL.md
"""

__all__ = ["ActorCritic", "PPOConfig", "train", "evaluate"]


def __getattr__(naam):
    """torch pas importeren als er echt om PPO gevraagd wordt.

    `factosim.train.migrate` moet bruikbaar zijn op een machine zonder torch
    -- de actie-afbeelding daarin is pure numpy en wordt daar getest.
    """
    if naam in __all__:
        from . import ppo
        return getattr(ppo, naam)
    raise AttributeError(f"module {__name__!r} heeft geen attribuut {naam!r}")
