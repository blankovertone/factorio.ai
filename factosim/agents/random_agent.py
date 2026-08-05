"""Random policy -- de vloer waar elke geleerde policy overheen moet.

Zie docs/FINDINGS.md F3 voor wat deze agent scoort per curriculum-taak.
Belangrijk: op t3 en t4 is dat exact nul, en dat is geen tegenvaller maar
het resultaat dat de hele curriculum-volgorde bepaalt.
"""

import numpy as np


class RandomAgent:
    """Uniform random plaatsen, met een kans op no-op.

    `place_prob` staat op 0.9 omdat dat overeenkomt met de baseline die in
    FINDINGS.md gemeten is. Verander je dat, dan meet je tegen een andere
    vloer -- noteer het in de experimentconfig.
    """

    def __init__(self, env, seed=0, place_prob=0.9):
        self.env = env
        self.rng = np.random.default_rng(seed)
        self.place_prob = place_prob

    def act(self, obs=None):
        return self.env.random_actions(self.rng, self.place_prob)

    def reset(self):
        pass
