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

from ..sim import ORE, PLATE


def _ketens():
    """De doelketens, opgehaald bij `tasks` in plaats van hier herhaald.

    Hier stond tot 2026-08-07 een tweede kopie van de layout, met absolute
    coordinaten. Toen de drill 3x3 werd schoof de keten op en bleef die kopie
    achter -- de agent probeerde toen een belt te leggen midden in de drill.
    Eén bron dus. Import staat lokaal omdat `tasks` de env importeert.
    """
    from .. import tasks
    return {ORE: tasks.ertsketen(), PLATE: tasks.plaatketen()}


class ScriptedAgent:
    """Bouwt de doelketen af, één cel per stap.

    Werkt alleen op de 12x12-curriculumtaken: de coördinaten in de ketens
    zijn absoluut. Op een ander grid of een andere ertsplek klopt het plan
    niet meer -- dan is dit geen bovengrens maar een bug.
    """

    def __init__(self, env, plan=None):
        self.env = env
        # Vlag op de env, geen hasattr op de doel-arrays: die bestaan pas na
        # de eerste reset, en dan zou deze agent afhangen van de volgorde
        # waarin hij en reset() aangeroepen worden.
        self._per_wereld = plan is None and getattr(env, "doelplan", False)
        if self._per_wereld:
            return                      # het plan komt bij elke act() vers

        ketens = _ketens()
        plan = plan if plan is not None else ketens.get(env.target)
        if plan is None:
            raise ValueError(
                f"geen scripted plan voor doel-item {env.target}; "
                f"bekend: {sorted(ketens)}")
        self._check_past_op_grid(plan)

        self.ys = np.array([c[0] for c in plan], np.int64)
        self.xs = np.array([c[1] for c in plan], np.int64)
        self.ents = np.array([c[2] for c in plan], np.int8)
        self.dirs = np.array([c[3] for c in plan], np.int64)

        # Via env.encode(), niet met de formule uit het hoofd -- die zit in
        # env.py en is daar getest als exacte inverse van decode().
        self.actions = env.encode(self.ys, self.xs, self.ents, self.dirs)

    def _check_past_op_grid(self, plan):
        h, w = self.env.cfg.height, self.env.cfg.width
        for (y, x, _, _) in plan:
            if not (0 <= y < h and 0 <= x < w):
                raise ValueError(
                    f"cel ({y},{x}) valt buiten het {h}x{w}-grid; de "
                    f"scripted ketens gaan uit van 12x12")

    def act(self, obs=None):
        """(N,) acties: per env de eerste cel uit het plan die nog niet klopt.

        Envs waar de keten compleet is zeggen `KLAAR` in plaats van een no-op
        -- de referentie hoort de bovengrens te zijn op elk gedrag dat we van
        een geleerde policy verwachten, ook op "weten wanneer je klaar bent".

        Geen loop over N -- het `argmax` doet alle werelden tegelijk.
        """
        from ..env import KLAAR
        if self._per_wereld:
            return self._act_per_wereld()

        ent = self.env.sim.ent[:, self.ys, self.xs]      # (N, K)
        todo = ent != self.ents
        k = todo.argmax(axis=1)
        a = self.actions[k]
        return np.where(todo.any(axis=1), a, KLAAR)

    def _act_per_wereld(self):
        """Zelfde idee, maar elke wereld heeft zijn eigen doellayout.

        Nodig zodra een trede de keten laat verspringen: dan is er geen
        gedeeld plan meer. De env houdt het doelplan bij als (N, K)-arrays
        met een `doel_geldig`-masker, want de keten is niet overal even lang.
        """
        from ..env import KLAAR
        e = self.env
        n = np.arange(e.sim.N)[:, None]
        ent = e.sim.ent[n, e.doel_y, e.doel_x]           # (N, K)

        todo = (ent != e.doel_ent) & e.doel_geldig
        k = todo.argmax(axis=1)
        rij = np.arange(e.sim.N)
        a = e.encode(e.doel_y[rij, k], e.doel_x[rij, k],
                     e.doel_ent[rij, k], e.doel_dir[rij, k])
        return np.where(todo.any(axis=1), a, KLAAR)

    def reset(self):
        pass
