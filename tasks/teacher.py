"""The script for learning task 1: the ceiling, and later the teacher.

It only uses what the observation shows. Like a player it follows the product
from the drill to the chest, and asks at every tile what must stand there. What
already stands right costs nothing, the rest costs actions. The cheapest way to
the chest is the repair; no work left means nothing is wrong.

It looks again before every action and remembers nothing, so it can also tell
what to do in a situation that somebody else made.
"""

from __future__ import annotations

import heapq
from collections.abc import Iterator
from itertools import count
from typing import NamedTuple

from game.chains import ORE_LETTERS, PRODUCTS, Tile
from game.world import EAST, NORTH, SOUTH, WEST
from tasks.episode import Action

DIRECTIONS = (NORTH, EAST, SOUTH, WEST)
STEP = {NORTH: (0, -1), EAST: (1, 0), SOUTH: (0, 1), WEST: (-1, 0)}
# What a player knows about the parts. Where a burner drill drops its ore, seen
# from its top-left tile:
DRILL_DROP = {NORTH: (0, -1), EAST: (2, 0), SOUTH: (1, 2), WEST: (-1, 1)}
UNDERGROUND_REACH = 5  # tiles from entrance to exit
BURNS = ("burner-mining-drill", "burner-inserter", "stone-furnace")
CHEST_SLOTS = 16
STACK = {"iron-plate": 100, "copper-plate": 100}  # everything else here: 50
ENOUGH_ORE = 50  # under a drill; less is gone within minutes


class Need(NamedTuple):
    """Something that must stand here for the product to get through."""
    name: str
    x: int
    y: int
    direction: int = NORTH
    underground: str | None = None

    def tiles(self) -> list[Tile]:
        size = 2 if self.name in ("burner-mining-drill", "stone-furnace") else 1
        return [(self.x + i, self.y + j) for j in range(size) for i in range(size)]


def _opposite(direction: int) -> int:
    return (direction + 4) % 8


class View:
    """The observation, by tile."""

    def __init__(self, observation: dict):
        self.product = observation["assignment"]["product"]
        self.chest: Tile = tuple(observation["assignment"]["chest"])
        self.is_plate = self.product not in ORE_LETTERS
        self.ground = observation["ground"]
        self.size = len(self.ground)
        self.entities = observation["state"]
        self.at = {(e["x"] + i, e["y"] + j): e for e in self.entities for j in range(e["h"]) for i in range(e["w"])}
        self.ore = {(o["x"], o["y"]): o["amount"] for o in observation["ores"] if o["name"] == PRODUCTS[self.product]}
        self.furnaces = [(e["x"], e["y"]) for e in self.entities if e["name"] == "stone-furnace"]
        self._work: dict[Need, list[Action] | None] = {}

    def ore_under(self, x: int, y: int) -> int:
        return sum(self.ore.get(t, 0) for t in Need("burner-mining-drill", x, y).tiles())

    def work(self, need: Need) -> list[Action] | None:
        """The actions that make it stand here, ready to run. None: impossible."""
        if need not in self._work:
            self._work[need] = self._find_work(need)
        return self._work[need]

    def _find_work(self, need: Need) -> list[Action] | None:
        fill = [Action("fill", need.x, need.y)] if need.name in BURNS else []
        here = self.at.get((need.x, need.y))
        if here and self._is(here, need):
            if need.name == "wooden-chest":
                return [Action("empty", need.x, need.y)] if self._is_full(here) else []
            return [] if here.get("fuel") else fill
        actions, seen = [], []
        for x, y in need.tiles():
            if not (0 <= x < self.size and 0 <= y < self.size) or self.ground[y][x] in "~C":
                return None
            e = self.at.get((x, y))
            if e in seen:
                continue
            if e and (e["name"] == "stone-furnace" or (x, y) == self.chest):
                return None  # needed itself
            if e:
                seen.append(e)
            if e or self.ground[y][x] == "T":
                actions.append(Action("remove", x, y))
        place = Action("place", need.x, need.y, need.name, need.direction, need.underground)
        return actions + [place] + fill

    @staticmethod
    def _is(e: dict, need: Need) -> bool:
        turns = need.name not in ("stone-furnace", "wooden-chest")
        return ((e["name"], e["x"], e["y"], e.get("underground")) == (need.name, need.x, need.y, need.underground)
                and (not turns or e["direction"] == need.direction))

    @staticmethod
    def _is_full(chest: dict) -> bool:
        return sum(-(-n // STACK.get(item, 50)) for item, n in chest["contents"].items()) >= CHEST_SLOTS


# A place on the way: what the product is in, and whether it is a plate already.
Stop = tuple[Need, bool]


def _after(view: View, need: Need, smelted: bool) -> Iterator[Stop]:
    """Everything that could take the product over from here."""
    x, y, d = need.x, need.y, need.direction
    if need.name == "burner-mining-drill":
        dx, dy = DRILL_DROP[d]
        yield from _dropped(view, x + dx, y + dy, smelted)
    elif need.name == "burner-inserter":
        dx, dy = STEP[d]
        yield from _dropped(view, x + dx, y + dy, smelted)
    elif need.name == "stone-furnace":
        for k, spots in {NORTH: [(0, -1), (1, -1)], EAST: [(2, 0), (2, 1)],
                         SOUTH: [(0, 2), (1, 2)], WEST: [(-1, 0), (-1, 1)]}.items():
            for dx, dy in spots:
                yield Need("burner-inserter", x + dx, y + dy, k), smelted
    elif need.underground == "entrance":
        dx, dy = STEP[d]
        for n in range(1, UNDERGROUND_REACH + 1):
            yield Need("underground-belt", x + n * dx, y + n * dy, d, "exit"), smelted
    else:  # a belt, or the exit of an underground one
        dx, dy = STEP[d]
        for turn in DIRECTIONS:
            if turn != _opposite(d):
                yield Need("transport-belt", x + dx, y + dy, turn), smelted
                yield Need("burner-inserter", x + STEP[turn][0], y + STEP[turn][1], turn), smelted
        yield Need("underground-belt", x + dx, y + dy, d, "entrance"), smelted


def _dropped(view: View, x: int, y: int, smelted: bool) -> Iterator[Stop]:
    """What can catch the product that a drill or inserter drops on this tile."""
    if (x, y) == view.chest:
        if smelted == view.is_plate:
            yield Need("wooden-chest", x, y), smelted
        return
    e = view.at.get((x, y))
    if e and e["name"] == "stone-furnace":
        if view.is_plate and not smelted:
            yield Need("stone-furnace", e["x"], e["y"]), True
        return
    if view.is_plate and not smelted and not view.furnaces:
        for i in (0, 1):
            for j in (0, 1):
                yield Need("stone-furnace", x - i, y - j), True
    for d in DIRECTIONS:
        yield Need("transport-belt", x, y, d), smelted
        yield Need("underground-belt", x, y, d, "entrance"), smelted


def _route(view: View, drill: Tile, limit: int) -> tuple[int, list[Need]] | None:
    """The cheapest way from a drill on this spot to the chest, if it takes at
    most `limit` actions: the number of actions and everything on the way."""
    order = count()  # at equal cost: first come, first served
    queue = []
    for d in DIRECTIONS:
        start = Need("burner-mining-drill", *drill, d), False
        work = view.work(start[0])
        if work is not None:
            queue.append((len(work), next(order), start, None))
    heapq.heapify(queue)
    came_from: dict[Stop, Stop | None] = {}
    while queue:
        cost, _, stop, previous = heapq.heappop(queue)
        if cost > limit:
            return None
        if stop in came_from:
            continue
        came_from[stop] = previous
        path, step = [], stop
        while step:
            path.append(step[0])
            step = came_from[step]
        if stop[0].name == "wooden-chest":
            return cost, path[::-1]
        # One tile cannot be two things on the same way.
        taken = {tile for need in path for tile in need.tiles()}
        for following in _after(view, *stop):
            if following in came_from or taken.intersection(following[0].tiles()):
                continue
            work = view.work(following[0])
            if work is not None:
                heapq.heappush(queue, (cost + len(work), next(order), following, stop))
    return None


def plan(observation: dict) -> list[tuple[Need, list[Action]]] | None:
    """The cheapest repair: what must still be done, from drill to chest."""
    view = View(observation)
    drills = [(e["x"], e["y"]) for e in view.entities
              if e["name"] == "burner-mining-drill" and view.ore_under(e["x"], e["y"]) >= ENOUGH_ORE]
    # A drill that has ore stays where it is. Otherwise: anywhere on the ore.
    spots = drills or sorted({(x - i, y - j) for x, y in view.ore for i in (0, 1) for j in (0, 1)
                              if view.ore_under(x - i, y - j) >= ENOUGH_ORE})
    best = None
    for spot in spots:
        found = _route(view, spot, best[0] if best else observation["actions_left"])
        # At equal cost the longest way: that one uses most of what is there.
        if found and (best is None or (found[0], -len(found[1])) < (best[0], -len(best[1]))):
            best = found
    if best is None:
        return None
    return [(need, view.work(need)) for need in best[1] if view.work(need)]


def script(observation: dict) -> Action:
    """The next action. "done" when nothing is left to do, or nothing helps."""
    todo = plan(observation)
    return todo[0][1][0] if todo else Action("done")
