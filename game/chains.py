"""The first production chains as a script, without AI (todo 2.3 to 2.6, 4.1a, 4.2c).

A chain is first drawn as a list of parts, with the top-left tile of the drill
at (0, 0). Building it and finding a spot for it both use that same list.
"""

from __future__ import annotations

from dataclasses import dataclass

from game.world import EAST, SOUTH, GameError, Result, World

# Enough for over 20 minutes. A drill burns 1 coal per 27 seconds, an inserter
# in these chains 1 per 4 minutes or so (measured 2026-12-31).
COAL = 50
COAL_INSERTER = 10

# What a chain can deliver, and the ore it takes.
PRODUCTS = {"iron-ore": "iron-ore", "copper-ore": "copper-ore", "coal": "coal", "stone": "stone",
            "iron-plate": "iron-ore", "copper-plate": "copper-ore"}
# Steel and bricks are not in PRODUCTS: learning task 1 draws from that list, so
# one more would change every situation it ever made. They are kept as an exam
# (Koen, 2026-12-31): a network never trains on them.
ORES = PRODUCTS | {"steel-plate": "iron-ore", "stone-brick": "stone"}
# How many furnaces the ore goes through, one after the other.
SMELTED = {"iron-plate": 1, "copper-plate": 1, "steel-plate": 2, "stone-brick": 1}
# How World.terrain() draws each ore.
ORE_LETTERS = {"iron-ore": "i", "copper-ore": "c", "coal": "k", "stone": "s"}

Tile = tuple[int, int]


@dataclass(frozen=True)
class Part:
    name: str
    x: int
    y: int
    size: int = 1
    direction: int = EAST
    coal: int = 0

    def tiles(self) -> list[Tile]:
        return [(self.x + dx, self.y + dy) for dy in range(self.size) for dx in range(self.size)]


def layout(belt: int = 0, corner: bool = False, furnace: int = 0) -> list[Part]:
    """drill -> [belt -> inserter] -> [furnace -> inserter] -> chest.

    `belt` is the number of belt tiles. It runs east; with a corner it turns
    south halfway, and everything after it continues south.
    `furnace` is how many furnaces follow each other: 1 for plates
    and bricks, 2 for steel."""
    if corner and belt < 2:
        raise ValueError("a corner takes at least 2 belts")
    parts = [Part("burner-mining-drill", 0, 0, size=2, coal=COAL)]
    x, y, direction = 2, 0, EAST  # where the drill drops its ore

    def add(name: str, size: int = 1, coal: int = 0) -> None:
        nonlocal x, y
        parts.append(Part(name, x, y, size, direction, coal))
        if direction == EAST:
            x += size
        else:
            y += size

    for i in range(belt):
        if corner and i == belt // 2:
            direction = SOUTH
        add("transport-belt")
    if belt:  # a belt cannot fill anything by itself
        add("burner-inserter", coal=COAL_INSERTER)
    for _ in range(furnace):
        add("stone-furnace", size=2, coal=COAL)
        add("burner-inserter", coal=COAL_INSERTER)
    add("wooden-chest")
    return parts


def _require(r: Result, what: str) -> Result:
    if not r.ok:
        raise GameError(f"{what}: {r.reason}")
    return r


def build(w: World, x: int, y: int, parts: list[Part]) -> Tile:
    """Builds the chain with its drill at (x, y); returns the final chest."""
    for part in parts:
        spot = x + part.x, y + part.y
        _require(w.place(part.name, *spot, part.direction), part.name)
        if part.coal:
            r = _require(w.insert(*spot, "coal", part.coal), f"coal in {part.name}")
            if r.count != part.coal:
                raise GameError(f"coal in {part.name}: only {r.count} of {part.coal} went in")
    return spot


def drill_chest(w: World, x: int, y: int) -> Tile:
    return build(w, x, y, layout())


def drill_belt_chest(w: World, x: int, y: int, length: int = 4, corner: bool = False) -> Tile:
    return build(w, x, y, layout(length, corner))


def drill_furnace_chest(w: World, x: int, y: int) -> Tile:
    return build(w, x, y, layout(furnace=1))


def drill_belt_furnace_chest(w: World, x: int, y: int, length: int = 4, corner: bool = False) -> Tile:
    return build(w, x, y, layout(length, corner, furnace=1))


def find_spot(ground: list[str], ore: list[str], amounts: dict[Tile, int], parts: list[Part],
              kind: str = "i") -> Tile | None:
    """Spot for the drill of this chain: the drill entirely on ore of one kind,
    and all tiles of the chain free. `amounts` is the ore per tile. The richest
    spot wins, because the nearest one is often at the poor edge and runs out; at
    a tie the one closest to the centre of the area."""
    h, w = len(ground), len(ground[0])
    drill = parts[0].tiles()
    tiles = [tile for part in parts for tile in part.tiles()]
    width, height = (max(tile[axis] for tile in tiles) + 1 for axis in (0, 1))
    spots = [
        (x, y)
        for y in range(h - height + 1) for x in range(w - width + 1)
        if all(ore[y + dy][x + dx] == kind for dx, dy in drill)
        and all(ground[y + dy][x + dx] == "." for dx, dy in tiles)
    ]

    def preference(spot: Tile) -> tuple[int, int]:
        x, y = spot
        under_drill = sum(amounts[x + dx, y + dy] for dx, dy in drill)
        return -under_drill, (x - w // 2) ** 2 + (y - h // 2) ** 2
    return min(spots, key=preference, default=None)


def spot_on_map(w: World, parts: list[Part], ore: str = "iron-ore") -> Tile | None:
    return find_spot(*w.terrain(), {(o["x"], o["y"]): o["amount"] for o in w.ores()}, parts, ORE_LETTERS[ore])


def build_on_map(w: World, product: str = "iron-plate", belt: int = 0, corner: bool = False) -> Tile:
    """Finds a spot on a real map by itself and builds a chain there that
    delivers `product`. The map must be centred on the ore it takes, see
    World.map: other ores are often outside the area."""
    ore = ORES[product]
    parts = layout(belt, corner, SMELTED.get(product, 0))
    spot = spot_on_map(w, parts, ore)
    if spot is None:
        raise GameError(f"no spot for the chain on the {ore}")
    return build(w, *spot, parts)
