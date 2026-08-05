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
from .env import FactoEnv, N_PLACEABLE
from .tasks import TASKS
from .render import render, legend

__version__ = "0.1.0"

__all__ = [
    "Config", "FactoSim", "FactoEnv", "TASKS", "render", "legend",
    "EMPTY", "DRILL", "BELT", "INSERTER", "FURNACE", "ASSEMBLER", "CHEST",
    "NO_ITEM", "ORE", "PLATE", "GEAR",
    "N_ENT", "N_ITEM", "N_PLACEABLE", "PLACEABLE",
]
