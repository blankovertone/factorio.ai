"""What everybody in learning task 1 knows about the parts of a factory."""

from __future__ import annotations

from game.world import EAST, NORTH, SOUTH, WEST

STEP = {NORTH: (0, -1), EAST: (1, 0), SOUTH: (0, 1), WEST: (-1, 0)}
# Where a burner drill drops its ore, seen from its top-left tile:
DRILL_DROP = {NORTH: (0, -1), EAST: (2, 0), SOUTH: (1, 2), WEST: (-1, 1)}
UNDERGROUND_REACH = 5  # tiles from entrance to exit
BURNS = ("burner-mining-drill", "burner-inserter", "stone-furnace")
CHEST_SLOTS = 16
STACK = {"iron-plate": 100, "copper-plate": 100, "steel-plate": 100, "stone-brick": 100}  # everything else here: 50
# A chain delivers 23 items in the whole test. With less room than this in the
# chest it needs a way out.
ROOM = 30

# What a furnace makes of each thing that is on its way to a product.
SMELTS_INTO = {"iron-ore": "iron-plate", "copper-ore": "copper-plate", "iron-plate": "steel-plate",
               "stone": "stone-brick"}


def room(contents: dict[str, int], item: str) -> int:
    """How many more of this item fit in a wooden chest with these contents."""
    others = sum(-(-n // STACK.get(name, 50)) for name, n in contents.items() if name != item)
    return (CHEST_SLOTS - others) * STACK.get(item, 50) - contents.get(item, 0)
