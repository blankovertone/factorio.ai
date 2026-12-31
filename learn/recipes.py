"""What the network may know about the recipes (DEC-32): how many steps every
item is away from the product of the assignment, and what burns.

It comes from the game and goes in with the observation, so the network learns
"this is one step before the product" and not "iron ore makes iron plates". It
says what something is for, not how to build anything.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from game.world import World
from tasks.episode import Repair


@dataclass(frozen=True)
class Recipes:
    made_from: dict[str, list[str]]
    fuels: list[str]

    @classmethod
    def read(cls, world: World) -> Recipes:
        code = Path(__file__).with_name("recipes.lua").read_text(encoding="utf-8")
        return cls(**json.loads(world.rcon.command("/silent-command " + code)))

    def steps(self, product: str) -> dict[str, int]:
        """The product itself is 0, what goes into it 1, and so on. What is not
        in here is of no use for this product."""
        found, todo = {product: 0}, [product]
        for item in todo:  # grows while it runs
            for part in self.made_from.get(item, []):
                if part not in found:
                    found[part] = found[item] + 1
                    todo.append(part)
        return found


class RepairWithRecipes(Repair):
    """The same practice environment, with the recipes in what a player sees."""

    def __init__(self, world: World):
        super().__init__(world)
        self.recipes = Recipes.read(world)

    def _observe(self, failed: str | None = None) -> dict:
        return super()._observe(failed) | {"steps": self.recipes.steps(self.situation.product),
                                           "fuels": self.recipes.fuels}
