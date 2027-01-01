"""The script for learning task 1: the ceiling, and later the teacher.

It only uses what the observation shows. Like a player it follows the product
from the drill to the chest, and asks at every tile what must stand there. It
looks for the way with the best reward: what already stands right costs nothing,
the rest costs actions and material, and what the way does not use must be
cleaned up. A full chest is fine: everything before it just waits (DEC-40).
It builds what is new first, then connects that from the chest back to the drill,
and cleans up last: until then the old line can work (DEC-42).

It looks again before every action and remembers nothing, so it can also tell
what to do in a situation that somebody else made.
"""

from __future__ import annotations

import heapq
from collections.abc import Iterator
from itertools import count
from typing import NamedTuple

from game.chains import ORES, SMELTED, Tile
from game.world import EAST, NORTH, SOUTH, WEST
from tasks.episode import ACTION_COST, Action
from tasks.line import BELTS, bend, dry, passage
from tasks.parts import BURNS, DRILL_DROP, STEP, UNDERGROUND_REACH

DIRECTIONS = (NORTH, EAST, SOUTH, WEST)
ENOUGH_ORE = 50  # under a drill; less is gone within minutes
ENOUGH_ORE_FOR = {"steel-plate": 100}  # its test takes twice as long
READY = 0  # furnaces the product still has to go through
NO_DIRECTION = ("stone-furnace", "wooden-chest")
CLOSE = 1e-9  # two costs that differ less are equal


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


class Work(NamedTuple):
    """What it takes to have a need stand here."""
    actions: list[Action]
    # Compared with cleaning up everything that stands here now. An underground end
    # counts as free of material, and passage() takes that back on open ground: no
    # step of the search may have a price below zero.
    cost: float
    extra: float  # compared with the best that could still come of what stands here


def _opposite(direction: int) -> int:
    return (direction + 4) % 8


def _straight_first(direction: int) -> list[int]:
    """The search keeps the first of two ways that cost the same, and a belt that
    goes straight on looks better (Koen)."""
    return sorted(DIRECTIONS, key=lambda d: d != direction)


def _spot(e: dict) -> Tile:
    return e["x"], e["y"]


class View:
    """The observation, by tile."""

    def __init__(self, observation: dict):
        self.product = observation["assignment"]["product"]
        self.chest: Tile = tuple(observation["assignment"]["chest"])
        self.furnaces = SMELTED.get(self.product, 0)
        self.enough_ore = ENOUGH_ORE_FOR.get(self.product, ENOUGH_ORE)
        self.ground, self.blocked = observation["ground"], observation["blocked"]
        self.prices = observation["prices"]
        self.at_start = {tuple(e) for e in observation["at_start"]}
        self.size = len(self.ground)
        self.entities = observation["state"]
        self.at = {(e["x"] + i, e["y"] + j): e for e in self.entities for j in range(e["h"]) for i in range(e["w"])}
        self.ore = {(o["x"], o["y"]): o["amount"] for o in observation["ores"] if o["name"] == ORES[self.product]}
        self.other_ore = {(o["x"], o["y"]) for o in observation["ores"] if o["name"] != ORES[self.product]}
        self._work: dict[Need, Work | None] = {}

    def ore_under(self, x: int, y: int) -> int:
        """Nothing when another ore lies there too: a drill mixes them, and the
        chain gets stuck on what it cannot use."""
        tiles = Need("burner-mining-drill", x, y).tiles()
        return 0 if self.other_ore.intersection(tiles) else sum(self.ore.get(t, 0) for t in tiles)

    def is_free(self, x: int, y: int) -> bool:
        """Free, or something that can be taken away."""
        return 0 <= x < self.size and 0 <= y < self.size and self.blocked[y][x] == "0"

    def price(self, name: str, x: int, y: int) -> float:
        """The material for one here: only what is added to the factory counts."""
        return 0.0 if (name, x, y) in self.at_start else self.prices[name]

    def cleaning(self, e: dict) -> float:
        """The cost of taking it away, with the material that comes back. A chest
        with something in it cannot go."""
        return 0.0 if self.is_stuck(e) else ACTION_COST - self.price(e["name"], *_spot(e))

    def at_best(self, e: dict) -> float:
        """The least that can come of it: it goes, or stays as a part of the way."""
        return min(0.0, self.cleaning(e), -self.free_end(e["name"]))

    def free_end(self, name: str) -> float:
        return self.prices[name] if name == "underground-belt" else 0.0

    def is_stuck(self, e: dict) -> bool:
        return _spot(e) == self.chest or (e["name"] == "wooden-chest" and bool(e["contents"]))

    def work(self, need: Need) -> Work | None:
        """The work to make it stand here. None: impossible."""
        if need not in self._work:
            self._work[need] = self._find_work(need)
        return self._work[need]

    def _find_work(self, need: Need) -> Work | None:
        # An inserter that moves coal takes its own fuel from it.
        burns = need.name in BURNS and not (need.name == "burner-inserter" and self.product == "coal")
        fill = [Action("fill", need.x, need.y)] if burns else []
        here = self.at.get((need.x, need.y))
        if here and self._is(here, need):
            fill = [] if here.get("fuel") else fill
            return self._priced(fill, len(fill) * ACTION_COST - self.cleaning(here), need, [here])
        place = Action("place", need.x, need.y, need.name, need.direction, need.underground)
        if here and _spot(here) == (need.x, need.y) and self._gives_way(here, need):
            fill = [] if here.get("fuel") else fill
            # Cleaning up what stands here is no action of its own any more.
            cost = len(fill) * ACTION_COST + self.price(need.name, need.x, need.y)
            return self._priced([place, *fill], cost, need, [here])
        actions, trees, in_the_way = [], 0, []
        for x, y in need.tiles():
            if not self.is_free(x, y):
                return None
            e = self.at.get((x, y))
            if e in in_the_way:
                continue
            if e and self.is_stuck(e):
                return None
            if e:
                in_the_way.append(e)
            trees += not e and self.ground[y][x] == "T"
            if e or self.ground[y][x] == "T":
                actions.append(Action("remove", x, y))
        cost = (trees + 1 + len(fill)) * ACTION_COST + self.price(need.name, need.x, need.y)
        return self._priced([*actions, place, *fill], cost, need, in_the_way)

    def _priced(self, actions: list[Action], cost: float, need: Need, here: list[dict]) -> Work:
        cost -= self.free_end(need.name)
        if need.name == "burner-mining-drill":
            # The way has one drill.
            cost += dry((need.x, need.y), self.ore, (need.name, need.x, need.y) not in self.at_start)
        return Work(actions, cost, cost + sum(self.cleaning(e) - self.at_best(e) for e in here))

    def joint(self, before: Need, need: Need) -> float:
        """The price of how these two follow each other, as in Flow.line_cost."""
        if before.name not in BELTS or need.name not in BELTS:
            return 0.0
        if before.underground != "entrance":
            return bend(before.direction, need.direction)
        end = self.free_end(need.name)
        return 2 * end + passage((before.x, before.y), (need.x, need.y), self.blocked, end)

    def changes_something(self, need: Need, actions: list[Action]) -> bool:
        """Does this take or turn what stands here already?"""
        return any(a.kind != "fill" for a in actions) and any(t in self.at for t in need.tiles())

    def _gives_way(self, e: dict, need: Need) -> bool:
        """Can it be placed right over this one? See World.place."""
        if e["name"] != need.name:
            return e["name"] in BELTS and need.name in BELTS
        # It keeps what it holds, and a furnace does not take a plate back: then
        # the inserter would wait forever.
        holds = e["name"] == "burner-inserter" and e["contents"] != (e["fuel"] or {})
        return need.underground is None and need.name not in NO_DIRECTION and not (holds and self.furnaces)

    @staticmethod
    def _is(e: dict, need: Need) -> bool:
        turns = need.name not in NO_DIRECTION
        return ((e["name"], e["x"], e["y"], e.get("underground")) == (need.name, need.x, need.y, need.underground)
                and (not turns or e["direction"] == need.direction))


# A place on the way, and what the product is there.
Stop = tuple[Need, int]


def _after(view: View, need: Need, form: int) -> Iterator[Stop]:
    """Everything that could take the product over from here."""
    x, y, d = need.x, need.y, need.direction
    if need.name == "burner-mining-drill":
        dx, dy = DRILL_DROP[d]
        yield from _dropped(view, x + dx, y + dy, d, form)
    elif need.name == "burner-inserter":
        dx, dy = STEP[d]
        yield from _dropped(view, x + dx, y + dy, d, form)
    elif need.name == "stone-furnace":
        for k, spots in {NORTH: [(0, -1), (1, -1)], EAST: [(2, 0), (2, 1)],
                         SOUTH: [(0, 2), (1, 2)], WEST: [(-1, 0), (-1, 1)]}.items():
            for dx, dy in spots:
                yield Need("burner-inserter", x + dx, y + dy, k), form
    elif need.underground == "entrance":
        dx, dy = STEP[d]
        for n in range(1, UNDERGROUND_REACH + 1):
            yield Need("underground-belt", x + n * dx, y + n * dy, d, "exit"), form
    else:  # a belt, or the exit of an underground one
        dx, dy = STEP[d]
        for turn in _straight_first(d):
            if turn != _opposite(d):
                yield Need("transport-belt", x + dx, y + dy, turn), form
                yield Need("burner-inserter", x + STEP[turn][0], y + STEP[turn][1], turn), form
        yield Need("underground-belt", x + dx, y + dy, d, "entrance"), form


def _dropped(view: View, x: int, y: int, direction: int, form: int) -> Iterator[Stop]:
    """What can catch the product that a drill or inserter in this direction drops
    on this tile."""
    if (x, y) == view.chest:
        if form == READY:
            yield Need("wooden-chest", x, y), form
        return
    if form > READY:
        for i in (0, 1):
            for j in (0, 1):
                yield Need("stone-furnace", x - i, y - j), form - 1
    for d in _straight_first(direction):
        yield Need("transport-belt", x, y, d), form
        yield Need("underground-belt", x, y, d, "entrance"), form


def _at_least(view: View) -> dict[Tile, float]:
    """For every tile: what the rest of the way to the chest costs at least. It
    only counts belts, and everything that stands or stood already as usable. Without it
    the search would look at the whole field before it goes around an obstacle."""
    belt = ACTION_COST + view.prices["transport-belt"]
    # Only under an obstacle; elsewhere belts cost less. Two ends, of which the one
    # that is there already counted as a belt.
    pair = max(0.0, 2 * ACTION_COST - belt)
    least = {view.chest: 0.0}
    known = view.at.keys() | {t for name, x, y in view.at_start for t in Need(name, x, y).tiles()}
    queue = [(0.0, view.chest)]
    while queue:
        cost, tile = heapq.heappop(queue)
        if cost > least[tile]:
            continue
        built = tile in known
        for dx, dy in STEP.values():
            under = False
            for n in range(1, UNDERGROUND_REACH + 1):
                t = tile[0] + n * dx, tile[1] + n * dy
                under = under or n > 1 and not view.is_free(t[0] - dx, t[1] - dy)
                price = 0.0 if built else belt if n == 1 else pair
                if (n == 1 or built or under) and view.is_free(*t) and cost + price < least.get(t, float("inf")) - CLOSE:
                    least[t] = cost + price
                    heapq.heappush(queue, (cost + price, t))
    return least


class Way(NamedTuple):
    """A way as far as it goes: the last stop and the way before it."""
    cost: float
    actions: int
    stop: Stop
    taken: frozenset[Tile]
    before: Way | None

    def needs(self) -> list[Need]:
        needs, way = [], self
        while way:
            needs.append(way.stop[0])
            way = way.before
        return needs[::-1]


def _from_belt(need: Need, before: Way | None) -> bool:
    return need.name == "burner-inserter" and before is not None and before.stop[0].name in BELTS


def _best_way(view: View, limit: int, between_belts: bool = False) -> Way | None:
    """The way to the chest with the lowest cost, that takes at most `limit`
    actions. The search takes the way first that can still become the cheapest.
    Only with `between_belts` an inserter may take from a belt and drop on one."""
    least = _at_least(view)
    # The bound counts a belt for every tile, but a new furnace covers two at once.
    furnace = 2 * (ACTION_COST + view.prices["transport-belt"])
    order = count()  # at equal cost: first come, first served
    queue: list[tuple[float, int, float, Way]] = []
    # An inserter that takes from a belt may not go on everywhere, so it must not
    # hide the same one behind a furnace.
    cheapest: dict[tuple[Stop, bool], float] = {}

    def add(stop: Stop, before: Way | None, extra: float) -> None:
        need, form = stop
        tiles = need.tiles()
        # One tile cannot be two things on the same way.
        if before and not before.taken.isdisjoint(tiles):
            return
        if not between_belts and before and need.name in BELTS and _from_belt(before.stop[0], before.before):
            return
        work = view.work(need)
        if work is None:
            return
        joint = view.joint(before.stop[0], need) if before else 0.0
        cost = work.cost + joint + (before.cost if before else 0.0)
        actions = len(work.actions) + (before.actions if before else 0)
        key = stop, _from_belt(need, before)
        if actions > limit or cost > cheapest.get(key, float("inf")) - CLOSE:
            return
        rest = max(0.0, min(least.get(t, float("inf")) for t in tiles) - form * furnace)
        if rest == float("inf"):
            return
        cheapest[key] = cost
        extra += work.extra + joint
        taken = before.taken.union(tiles) if before else frozenset(tiles)
        heapq.heappush(queue, (round(extra + rest, 9), next(order), extra, Way(cost, actions, stop, taken, before)))

    for spot in sorted({(x - i, y - j) for x, y in view.ore for i in (0, 1) for j in (0, 1)}):
        if view.ore_under(*spot) >= view.enough_ore:
            for d in DIRECTIONS:
                add((Need("burner-mining-drill", *spot, d), view.furnaces), None, 0.0)
    # What a way costs in the end is its cost plus cleaning up everything; what
    # it costs at least is `extra` plus the cleaning that nothing can save.
    unavoidable = sum(view.at_best(e) for e in view.entities)
    everything = sum(view.cleaning(e) for e in view.entities)
    best = None
    while queue:
        bound, _, extra, way = heapq.heappop(queue)
        if best and unavoidable + bound >= everything + best.cost - CLOSE:
            break
        if way.cost > cheapest[way.stop, _from_belt(way.stop[0], way.before)] + CLOSE:
            continue  # a cheaper way to the same place was found since
        need, form = way.stop
        if need.name == "wooden-chest":
            if best is None or way.cost < best.cost - CLOSE:
                best = way
            continue
        for following in _after(view, need, form):
            add(following, way, extra)
    return best


def plan(observation: dict) -> list[tuple[Need | None, list[Action]]] | None:
    """What must still be done: what is new, from drill to chest, then what changes
    the old line, from chest to drill, and then the cleaning up (without a need).
    None when nothing helps."""
    view = View(observation)
    limit = observation["actions_left"]
    # A belt goes on as a belt (Koen, DEC-39). The price alone does not say so: an
    # inserter that moves coal needs no fuel, and then costs less than a bend.
    way = _best_way(view, limit) or _best_way(view, limit, between_belts=True)
    if way is None:
        return None
    needs = way.needs()
    todo = [(need, view.work(need).actions) for need in needs if view.work(need).actions]
    connect = [t for t in todo if view.changes_something(*t)]
    todo = [t for t in todo if t not in connect] + connect[::-1]
    left = [e for e in view.entities if not view.is_stuck(e)
            and way.taken.isdisjoint((e["x"] + i, e["y"] + j) for i in range(e["w"]) for j in range(e["h"]))]
    # The dearest first, in case there are not enough actions for everything.
    left.sort(key=lambda e: -view.prices[e["name"]])
    return todo + [(None, [Action("remove", *_spot(e))]) for e in left]


def script(observation: dict) -> Action:
    """The next action. "done" when nothing is left to do, or nothing helps."""
    todo = plan(observation)
    return todo[0][1][0] if todo else Action("done")
