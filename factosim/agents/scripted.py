"""Scripted oplosser -- de bovengrens waar een geleerde policy naartoe moet.

De random agent geeft je de vloer (F3), maar zonder plafond weet je niet of
`frac_nonzero = 0,04` een doorbraak is of een schim. Deze agent bouwt de
keten die de taak vraagt, cel voor cel, en scoort per definitie 100 %.

Ontwerp: niet een vast script per taak, maar één doellayout per doel-item.
De agent kijkt elke stap naar `sim.ent` en plaatst de eerste cel die nog niet
klopt. Daardoor werkt dezelfde plan-definitie voor t1 (alleen een gat), t2
(een stuk belt) en t4 (het hele ding) -- het verschil zit in wat de taak al
had voorgebouwd, niet in de agent.
"""

import numpy as np

from ..sim import (BELT, CHEST, DRILL, FURNACE, INSERTER, ORE, PLATE,
                   PLACEABLE)

N_PLACEABLE = len(PLACEABLE)

# De ertsketen: drill -> belt -> inserter -> chest. Dit is exact de layout
# die tasks._base_line() gedeeltelijk voorbouwt.
ORE_CHAIN = ([(7, 1, DRILL, 1)]
             + [(7, x, BELT, 1) for x in range(2, 8)]
             + [(7, 8, INSERTER, 1), (7, 9, CHEST, 1)])

# De plaatketen: erts gaat via een inserter de furnace in, en de plaat er aan
# de andere kant weer uit. Twee tegels langer, dus x loopt hier tot 10.
PLATE_CHAIN = ([(7, 1, DRILL, 1)]
               + [(7, x, BELT, 1) for x in range(2, 7)]
               + [(7, 7, INSERTER, 1), (7, 8, FURNACE, 1),
                  (7, 9, INSERTER, 1), (7, 10, CHEST, 1)])

CHAIN_FOR_ITEM = {ORE: ORE_CHAIN, PLATE: PLATE_CHAIN}


class ScriptedAgent:
    """Bouwt de doelketen af, één cel per stap.

    Werkt alleen op de 12x12-curriculumtaken: de coördinaten in de ketens
    zijn absoluut. Op een ander grid of een andere ertsplek klopt het plan
    niet meer -- dan is dit geen bovengrens maar een bug.
    """

    def __init__(self, env, plan=None):
        self.env = env
        plan = plan if plan is not None else CHAIN_FOR_ITEM.get(env.target)
        if plan is None:
            raise ValueError(
                f"geen scripted plan voor doel-item {env.target}; "
                f"bekend: {sorted(CHAIN_FOR_ITEM)}")
        self._check_past_op_grid(plan)

        self.ys = np.array([c[0] for c in plan], np.int64)
        self.xs = np.array([c[1] for c in plan], np.int64)
        self.ents = np.array([c[2] for c in plan], np.int8)
        self.dirs = np.array([c[3] for c in plan], np.int64)

        cells = self.ys * env.cfg.width + self.xs
        types = np.array([PLACEABLE.index(int(e)) for e in self.ents])
        self.actions = 1 + (cells * N_PLACEABLE + types) * 4 + self.dirs

    def _check_past_op_grid(self, plan):
        h, w = self.env.cfg.height, self.env.cfg.width
        for (y, x, _, _) in plan:
            if not (0 <= y < h and 0 <= x < w):
                raise ValueError(
                    f"cel ({y},{x}) valt buiten het {h}x{w}-grid; de "
                    f"scripted ketens gaan uit van 12x12")

    def act(self, obs=None):
        """(N,) acties: per env de eerste cel uit het plan die nog niet klopt.

        Envs waar de keten al compleet is doen een no-op. Geen loop over N --
        het `argmax` doet alle werelden tegelijk.
        """
        ent = self.env.sim.ent[:, self.ys, self.xs]      # (N, K)
        todo = ent != self.ents
        k = todo.argmax(axis=1)
        a = self.actions[k]
        return np.where(todo.any(axis=1), a, 0)

    def reset(self):
        pass
