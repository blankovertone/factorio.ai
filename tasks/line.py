"""What the finished line looks like, as a price (Koen, DEC-41 and DEC-43).

Counted once, at the end of an episode that succeeded, over the buildings that
took part. The reward and the script use the same functions, so both want the
same line.

The numbers only have to put things in the right order. To add a belt costs
0.0035: an action and its material.
"""

from __future__ import annotations

from game.chains import Tile

BELTS = ("transport-belt", "underground-belt")
# Where a belt goes on in another direction. One action changes one tile, and that
# takes away two bends at most: below half an action (0.002) a line that works is
# never changed for its bends. It only decides between ways to build one.
BEND_COST = 0.0009
# For every tile an underground belt passes that could have had a belt. More than
# that belt, so both ends stand tight against the obstacle, and on open ground
# plain belts stay far cheaper.
OPEN_TILE_COST = 0.004
# For every tile with next to no ore under a drill. More than one belt extra to
# reach a better place. Three of them cost less than another drill (0.018), so one
# that works stays where it is, and no more than a useless building (0.015), so a
# success stays worth more than a failure.
DRY_TILE_COST = 0.005
FRESH = 10  # ore on one tile


def bend(direction: int, following: int) -> float:
    return BEND_COST if direction != following else 0.0


def passage(a: Tile, b: Tile, blocked: list[str], end: float) -> float:
    """From underground entrance to exit. `end` is the material in one of them.
    Under an obstacle both are free of material: two actions then cost less than
    any way around, so one pair that reaches always wins. Without an obstacle
    they keep their price."""
    (x1, y1), (x2, y2) = sorted((a, b))
    hidden = [(x, y) for x in range(x1, x2 + 1) for y in range(y1, y2 + 1)][1:-1]
    free = sum(blocked[y][x] == "0" for x, y in hidden)
    return free * OPEN_TILE_COST - (2 * end if free < len(hidden) else 0.0)


def dry(drill: Tile, ore: dict[Tile, int]) -> float:
    x, y = drill
    return DRY_TILE_COST * sum(ore.get((x + i, y + j), 0) < FRESH for i in (0, 1) for j in (0, 1))
