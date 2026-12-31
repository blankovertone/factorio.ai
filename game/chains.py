"""The first production chains as a script, without AI (todo 2.3 to 2.6).

Each function builds one chain on iron ore, with the top-left tile of the drill
at (x, y), and returns the position of the final chest.
"""

from __future__ import annotations

from game.world import EAST, GameError, Result, World

# Enough for over 20 minutes. A drill burns 1 coal per 27 seconds, an inserter
# in these chains 1 per 4 minutes or so (measured 2026-12-31).
COAL = 50
COAL_INSERTER = 10


def _require(r: Result, what: str) -> Result:
    if not r.ok:
        raise GameError(f"{what}: {r.reason}")
    return r


def _fill(w: World, x: int, y: int, item: str, count: int, what: str) -> None:
    r = _require(w.insert(x, y, item, count), what)
    if r.count != count:
        raise GameError(f"{what}: only {r.count} of {count} went in")


def _drill(w: World, x: int, y: int) -> tuple[int, int]:
    r = _require(w.place("burner-mining-drill", x, y, EAST), "drill")
    _fill(w, x, y, "coal", COAL, "coal in drill")
    return r.output


def _inserter_to_chest(w: World, x: int, y: int) -> tuple[int, int]:
    r = _require(w.place("burner-inserter", x, y, EAST), "inserter")
    _fill(w, x, y, "coal", COAL_INSERTER, "coal in inserter")
    _require(w.place("wooden-chest", *r.output), "chest")
    return r.output


def drill_chest(w: World, x: int, y: int) -> tuple[int, int]:
    chest = _drill(w, x, y)
    _require(w.place("wooden-chest", *chest), "chest")
    return chest


def drill_belt_chest(w: World, x: int, y: int, length: int = 4) -> tuple[int, int]:
    """A belt cannot fill a chest by itself: that takes an inserter."""
    bx, by = _drill(w, x, y)
    for i in range(length):
        _require(w.place("transport-belt", bx + i, by, EAST), "belt")
    return _inserter_to_chest(w, bx + length, by)


def drill_furnace_chest(w: World, x: int, y: int) -> tuple[int, int]:
    fx, fy = _drill(w, x, y)
    _require(w.place("stone-furnace", fx, fy), "furnace")
    _fill(w, fx, fy, "coal", COAL, "coal in furnace")
    return _inserter_to_chest(w, fx + 2, fy)


# Tiles of drill_furnace_chest relative to the drill: 6 wide, 2 high.
DRILL_TILES = [(dx, dy) for dx in (0, 1) for dy in (0, 1)]
OTHER_TILES = [(dx, dy) for dx in (2, 3) for dy in (0, 1)] + [(4, 0), (5, 0)]


def find_spot(ground: list[str], ore: list[str], amounts: dict[tuple[int, int], int],
              kind: str = "i") -> tuple[int, int] | None:
    """Spot for drill_furnace_chest: the drill entirely on ore, and all tiles
    free. `amounts` is the ore per tile. The richest spot wins, because the
    nearest one is often at the poor edge and runs out; at a tie the one closest
    to the centre of the area."""
    h, w = len(ground), len(ground[0])
    spots = [
        (x, y)
        for y in range(h - 1) for x in range(w - 5)
        if all(ore[y + dy][x + dx] == kind for dx, dy in DRILL_TILES)
        and all(ground[y + dy][x + dx] == "." for dx, dy in DRILL_TILES + OTHER_TILES)
    ]

    def preference(spot: tuple[int, int]) -> tuple[int, int]:
        x, y = spot
        under_drill = sum(amounts[x + dx, y + dy] for dx, dy in DRILL_TILES)
        return -under_drill, (x - w // 2) ** 2 + (y - h // 2) ** 2
    return min(spots, key=preference, default=None)


def spot_on_map(w: World) -> tuple[int, int] | None:
    return find_spot(*w.terrain(), {(o["x"], o["y"]): o["amount"] for o in w.ores()})


def build_on_map(w: World) -> tuple[int, int]:
    """Finds a spot on a real map by itself and builds the plate chain there."""
    spot = spot_on_map(w)
    if spot is None:
        raise GameError("no spot for the chain on the iron ore")
    return drill_furnace_chest(w, *spot)
