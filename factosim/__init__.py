"""factosim -- gevectoriseerde mini-Factorio als RL-environment.

Publieke API (bewust klein gehouden):

    from factosim import Config, FactoSim, FactoEnv, TASKS

Alles wat een trainingsloop nodig heeft zit in `Config`, `FactoEnv` en
`TASKS`. `FactoSim` heb je alleen nodig als je zelf entiteiten plaatst
(demo's, tests, curriculum-prebuilds).
"""

from .sim import (
    Config, FactoSim,
    EMPTY, DRILL, BELT, INSERTER, FURNACE, ASSEMBLER, CHEST,
    NO_ITEM, ORE, PLATE, GEAR,
    N_ENT, N_ITEM, PLACEABLE,
)
from .env import FactoEnv, GERICHT, ONGERICHT, KLAAR, NOOP
from .tasks import TASKS
from .render import render, legend

__version__ = "0.2.0"     # actie- en observatieformaat v2, zie env.py

__all__ = [
    "Config", "FactoSim", "FactoEnv", "TASKS", "render", "legend",
    "EMPTY", "DRILL", "BELT", "INSERTER", "FURNACE", "ASSEMBLER", "CHEST",
    "NO_ITEM", "ORE", "PLATE", "GEAR",
    "N_ENT", "N_ITEM", "PLACEABLE", "GERICHT", "ONGERICHT", "KLAAR", "NOOP",
]
