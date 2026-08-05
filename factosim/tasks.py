"""
Curriculum. Dit is het belangrijkste bestand van de repo.

Uit de random baseline blijkt: op een leeg grid bouwt willekeurig plaatsen
NOOIT een werkende keten. Reward is dan altijd 0, dus PPO krijgt geen enkel
gradientsignaal en leert per definitie niets. Je hebt taken nodig waar
random af en toe per ongeluk scoort -- dat is je startpunt.

Elke taak bouwt een deel voor en laat de agent de rest afmaken.
"""

import numpy as np
from .sim import Config, BELT, DRILL, INSERTER, FURNACE, CHEST, ASSEMBLER, PLATE, ORE
from .env import FactoEnv

ORE_PATCH = (7, 1, 2, 2)


def _line(env, cells):
    for (y, x, ent, d) in cells:
        env.sim.place(np.arange(env.sim.N), np.full(env.sim.N, y),
                      np.full(env.sim.N, x), np.full(env.sim.N, ent),
                      np.full(env.sim.N, d))


class Task(FactoEnv):
    def __init__(self, prebuild, budget, **kw):
        self._prebuild = prebuild
        super().__init__(build_steps=budget, **kw)

    def reset(self):
        obs = super().reset()
        self._prebuild(self)
        return self.observe()


def _base_line(gap=None):
    cells = [(7, 1, DRILL, 1)]
    cells += [(7, x, BELT, 1) for x in range(2, 8) if x != gap]
    cells += [(7, 8, INSERTER, 1), (7, 9, CHEST, 1)]
    return cells


def t1_gap(cfg=None, **kw):
    """1 ontbrekende belt-tegel. Random moet dit soms kunnen vinden."""
    cells = _base_line(gap=5)
    return Task(lambda e: _line(e, cells), budget=6,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                target_item=ORE, **kw)


def t2_belt(cfg=None, **kw):
    """Drill, inserter en chest staan er. Bouw zelf de belt ertussen."""
    cells = [(7, 1, DRILL, 1), (7, 8, INSERTER, 1), (7, 9, CHEST, 1)]
    return Task(lambda e: _line(e, cells), budget=12,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                target_item=ORE, **kw)


def t3_smelt(cfg=None, **kw):
    """Erts komt binnen. Bouw furnace + inserters + chest."""
    cells = [(7, 1, DRILL, 1)] + [(7, x, BELT, 1) for x in range(2, 7)]
    return Task(lambda e: _line(e, cells), budget=16,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                target_item=PLATE, **kw)


def t4_scratch(cfg=None, **kw):
    """Leeg grid. Hier faalt random gegarandeerd -- pas aanpakken met
    een policy die t1-t3 al geleerd heeft."""
    return Task(lambda e: None, budget=24,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                target_item=ORE, **kw)


TASKS = {"t1_gap": t1_gap, "t2_belt": t2_belt,
         "t3_smelt": t3_smelt, "t4_scratch": t4_scratch}

# De curriculum-volgorde. Hard, niet een voorkeur: op t3/t4 scoort random
# nooit, dus daar is de gradient nul zonder warm start. Zie docs/FINDINGS.md.
CURRICULUM = ["t1_gap", "t2_belt", "t3_smelt", "t4_scratch"]


def make(name, cfg=None, **kw):
    """Bouw een taak op naam. Handig voor configs en CLI-flags."""
    if name not in TASKS:
        raise KeyError(f"onbekende taak {name!r}; keuze: {sorted(TASKS)}")
    return TASKS[name](cfg=cfg, **kw)
