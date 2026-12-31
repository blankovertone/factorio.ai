"""Free machines to measure with: an endless full belt, a drain, and power.

None of this exists in a normal game. It is only for finding out what a layout
can do when nothing outside it is in the way.
"""

from __future__ import annotations

from game.world import World

# What a basic belt carries, measured in tests/ingame/test_rig.py.
FULL_BELT = 900  # items per minute
FULL_LANE = FULL_BELT / 2
MINUTE = 3600  # ticks
# Not a multiple of the 8.53 ticks between two items on a full lane, or every look would see
# the same moment of the pattern.
LOOK_EVERY = 37
# How far an item travels in a minute, in tiles.
BELT_SPEED = FULL_LANE / 4


def _rig(w: World, kind: str, x: int, y: int, **options) -> tuple[int, int] | None:
    r = w._lua("rig", kind=kind, x=x + w.x0, y=y + w.y0, **options)
    return (r["x"] - w.x0, r["y"] - w.y0) if "x" in r else None


def supply(w: World, x: int, y: int, direction: int, item: str = "copper-cable") -> None:
    """Keeps the belt tile (x, y) completely full. Takes 3 tiles before it."""
    _rig(w, "supply", x, y, direction=direction, item=item)


def drain(w: World, x: int, y: int, direction: int) -> None:
    """Empties the belt that ends at (x, y), for ever. Takes 3 tiles after it."""
    _rig(w, "drain", x, y, direction=direction)


def counting_drain(w: World, x: int, y: int, direction: int) -> tuple[int, int]:
    """Like drain(), into a chest at the tile returned. The chest holds 9600
    cables, over 10 minutes of a full belt; then it blocks."""
    return _rig(w, "count", x, y, direction=direction)


def power(w: World, x: int, y: int) -> None:
    """Unlimited power for every pole that reaches these 2x2 tiles."""
    _rig(w, "power", x, y)


def endless_chest(w: World, x: int, y: int) -> None:
    """A chest that throws away everything it gets, so it never fills up."""
    _rig(w, "void", x, y)


def endless_supply(w: World, x: int, y: int, item: str) -> None:
    """A chest that is never empty, for inserters to take from."""
    _rig(w, "stock", x, y, item=item)


def refuel(w: World) -> int:
    """Gives every burner machine nuclear fuel, the longest there is: a drill runs
    4 hours and 28 minutes on it, just as fast as on coal. Returns how many."""
    return w._lua("rig", kind="fuel", x=0, y=0, area=w.area, item="nuclear-fuel")["count"]


def lane_flow(looks: list[dict]) -> dict[str, float]:
    """Items per minute in each lane, from many looks at a belt tile. Only right
    for a belt that never stands still: then flow is density times speed."""
    return {lane: sum(sum(look["lanes"][lane].values()) for look in looks) / len(looks) * BELT_SPEED
            for lane in ("left", "right")}
