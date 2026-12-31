"""An action as the numbers the network chooses, and back.

One choice says what happens where: every kind x 32 x 32 tiles, plus "done". Only
for "place" there is more to choose: the building, its direction and, for an
underground belt, which end. Those are chosen for that tile.
"""

from __future__ import annotations

from typing import NamedTuple

from learn.encoding import DIRECTIONS
from tasks import episode
from tasks.episode import BUILDINGS, Action
from tasks.faults import SIZE

# "place" first: the network relies on it. The rest follows the task.
KINDS = ("place", *(k for k in episode.KINDS if k not in ("place", "done")))
TILES = SIZE * SIZE
DONE = len(KINDS) * TILES
ENDS = ("entrance", "exit")
NONE = -1  # this choice does not exist for this action


class Label(NamedTuple):
    where: int  # kind * TILES + y * SIZE + x, or DONE
    building: int = NONE
    direction: int = NONE
    end: int = NONE


def to_label(a: Action) -> Label:
    if a.kind == "done":
        return Label(DONE)
    where = KINDS.index(a.kind) * TILES + a.y * SIZE + a.x
    if a.kind != "place":
        return Label(where)
    # The game reads a missing end as an entrance.
    end = ENDS.index(a.underground or "entrance") if a.name == "underground-belt" else NONE
    return Label(where, BUILDINGS.index(a.name), DIRECTIONS.index(a.direction), end)


def to_action(label: Label) -> Action:
    if label.where == DONE:
        return Action("done")
    kind, tile = divmod(label.where, TILES)
    y, x = divmod(tile, SIZE)
    if KINDS[kind] != "place":
        return Action(KINDS[kind], x, y)
    name = BUILDINGS[label.building]
    end = ENDS[label.end] if name == "underground-belt" else None
    return Action("place", x, y, name, DIRECTIONS[label.direction], end)


def same_effect(observation: dict, a: Action, b: Action) -> bool:
    """Another tile of the same building, or another direction for something that
    has none, is not a different answer."""
    if a.kind != b.kind:
        return False
    if a.kind == "done":
        return True
    if a.kind == "place":
        turns = a.name not in ("stone-furnace", "wooden-chest")
        return (a.x, a.y, a.name, a.underground) == (b.x, b.y, b.name, b.underground) and (
            not turns or a.direction == b.direction)

    def target(c: Action) -> tuple[int, int]:
        return next(((e["x"], e["y"]) for e in observation["state"]
                     if e["x"] <= c.x < e["x"] + e["w"] and e["y"] <= c.y < e["y"] + e["h"]), (c.x, c.y))
    return target(a) == target(b)
