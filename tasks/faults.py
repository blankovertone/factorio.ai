"""Learning task 1: from a seed to a small factory with one fault in it.

Everything here is plain data, worked out before the game is touched. `stage`
then builds the working chain, breaks it, and lets the fault show itself.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass, replace

from game import chains
from game.chains import Part, Tile
from game.world import EAST, NORTH, SOUTH, WEST, GameError, Ore, World

SIZE = 32  # tiles, both ways
MARGIN = 3  # free tiles at the edge, so there is always a way around
MAX_BELT = 8
# After the fault appears: long enough for everything behind it to run empty
# and everything before it to fill up.
SHOW_TICKS = 3600

STEP = {NORTH: (0, -1), EAST: (1, 0), SOUTH: (0, 1), WEST: (-1, 0)}


@dataclass(frozen=True)
class Obstacle:
    kind: str
    x: int
    y: int
    direction: int = NORTH

    def tiles(self) -> set[Tile]:
        if self.kind != "cliff":
            return {(self.x, self.y)}
        # Measured, see test_nature.py. A cliff only fits where both x and y are
        # 2 more than a multiple of 4.
        dx, dy = (range(-1, 1), range(-2, 3)) if self.direction == NORTH else (range(-2, 2), range(-1, 2))
        return {(self.x + i, self.y + j) for i in dx for j in dy}


@dataclass(frozen=True)
class Changes:
    """What turns the working chain into the broken one, in this order."""
    remove: tuple[Tile, ...] = ()
    obstacles: tuple[Obstacle, ...] = ()
    build: tuple[Part, ...] = ()
    fill_chest: bool = False
    ore: tuple[Ore, ...] | None = None  # instead of the usual patch
    cold: bool = False  # broken from the start, never worked


@dataclass(frozen=True)
class Situation:
    seed: int
    fault: str
    product: str
    chain: tuple[Part, ...]  # as it should be, in the order the product travels
    ore: tuple[Ore, ...]
    changes: Changes
    scenery: tuple[Obstacle, ...]  # trees and water that are in nobody's way
    warm_ticks: int  # how long the chain worked before it broke

    @property
    def chest(self) -> Tile:
        return self.chain[-1].x, self.chain[-1].y


# --- the working chain ----------------------------------------------------------

def _turn(part: Part) -> Part:
    """A quarter turn clockwise around (0, 0)."""
    return replace(part, x=-part.y - part.size + 1, y=part.x, direction=(part.direction + 2) % 8)


def _mirror(part: Part) -> Part:
    flipped = {NORTH: SOUTH, SOUTH: NORTH}.get(part.direction, part.direction)
    return replace(part, y=-part.y - part.size + 1, direction=flipped)


def random_chain(rng: random.Random, product: str) -> tuple[Part, ...]:
    belt = rng.randint(0, MAX_BELT)
    corner = belt >= 2 and rng.random() < 0.5
    drill, *rest = chains.layout(belt, corner, furnace=product.endswith("-plate"))
    if rng.random() < 0.5:
        rest = [_mirror(p) for p in rest]  # not the drill: it always drops on its left
    parts = [drill, *rest]
    for _ in range(rng.randrange(4)):
        parts = [_turn(p) for p in parts]
    tiles = [t for p in parts for t in p.tiles()]
    dx, dy = (rng.randint(MARGIN - min(t[axis] for t in tiles), SIZE - 1 - MARGIN - max(t[axis] for t in tiles))
              for axis in (0, 1))
    return tuple(replace(p, x=p.x + dx, y=p.y + dy) for p in parts)


def _tiles(parts: tuple[Part, ...]) -> set[Tile]:
    return {t for p in parts for t in p.tiles()}


def _ore_tiles(ore: tuple[Ore, ...]) -> set[Tile]:
    return {(x, y) for o in ore for x in range(o.x, o.x + o.w) for y in range(o.y, o.y + o.h)}


def _named(chain: tuple[Part, ...], name: str) -> list[Part]:
    return [p for p in chain if p.name == name]


def _patch(rng: random.Random, name: str, drill: Part) -> tuple[Ore, ...]:
    left, up, right, down = (rng.randint(0, 2) for _ in range(4))
    return (Ore(name, drill.x - left, drill.y - up, 2 + left + right, 2 + up + down, rng.randrange(500, 3000)),)


# --- the faults: Changes, or None when this chain cannot have that fault ------------

def _swap(old: Part, *new: Part, **more) -> Changes:
    return Changes(remove=((old.x, old.y),), build=new, **more)


def drill_turned(rng, chain, ore):
    drill = chain[0]
    return _swap(drill, replace(drill, direction=(drill.direction + rng.choice([2, 4, 6])) % 8))


def belt_reversed(rng, chain, ore):
    belts = _named(chain, "transport-belt")
    if len(belts) < 2:  # on one belt the inserter still finds everything
        return None
    first = rng.randrange(len(belts))
    part = belts[first:rng.randint(first + 1, len(belts))]
    # Back to where the product comes from, also in the corner.
    came_from = {b: belts[i - 1].direction if i else b.direction for i, b in enumerate(belts)}
    return Changes(remove=tuple((b.x, b.y) for b in part),
                   build=tuple(replace(b, direction=(came_from[b] + 4) % 8) for b in part))


def inserter_turned(rng, chain, ore):
    inserters = _named(chain, "burner-inserter")
    if not inserters:
        return None
    inserter = rng.choice(inserters)
    # In a chain that worked it would put plates back on the ore belt or in the
    # furnace, which then waits for more plates to make steel: a second fault.
    return _swap(inserter, replace(inserter, direction=(inserter.direction + 4) % 8),
                 cold=bool(_named(chain, "stone-furnace")))


def coal_gone(rng, chain, ore):
    # An inserter that moves coal fuels itself with it, so it never runs out.
    machine = rng.choice([p for p in chain if p.coal and not (p.name == "burner-inserter" and ore[0].name == "coal")])
    return _swap(machine, replace(machine, coal=0))


def ore_gone(rng, chain, ore):
    drill, name = chain[0], ore[0].name
    poor = Ore(name, drill.x, drill.y, 2, 2, rng.randint(1, 2))
    w, h = rng.randint(3, 5), rng.randint(3, 5)
    rich = Ore(name, drill.x + rng.randint(-w - 3, 5), drill.y + rng.randint(-h - 3, 5), w, h, rng.randrange(500, 3000))
    inside = 1 <= rich.x <= SIZE - 1 - w and 1 <= rich.y <= SIZE - 1 - h
    if not inside or _ore_tiles((rich,)) & _tiles(chain):
        return None
    return Changes(ore=(poor, rich))


def chest_full(rng, chain, ore):
    return Changes(fill_chest=True)


def belt_short(rng, chain, ore):
    belts = _named(chain, "transport-belt")
    if len(belts) < 2:
        return None
    missing = rng.randint(1, min(3, len(belts) - 1))
    return Changes(remove=tuple((b.x, b.y) for b in belts[-missing:]))


def no_inserter(rng, chain, ore):
    if chain[1].name != "transport-belt":
        return None
    inserter = _named(chain, "burner-inserter")[0]
    return _swap(inserter, Part("transport-belt", inserter.x, inserter.y, direction=inserter.direction))


def inserter_moved(rng, chain, ore):
    inserters = _named(chain, "burner-inserter")
    if not inserters:
        return None
    inserter = rng.choice(inserters)
    dx, dy = STEP[(inserter.direction + 2) % 8]
    aside = rng.choice([-2, -1, 1, 2])
    x, y = inserter.x + aside * dx, inserter.y + aside * dy
    if (x, y) in _tiles(chain):
        return None
    return _swap(inserter, replace(inserter, x=x, y=y))


def belt_gap(rng, chain, ore):
    belts = _named(chain, "transport-belt")
    if len(belts) < 3:
        return None
    first = rng.randint(1, len(belts) - 2)
    gap = belts[first:min(first + rng.randint(1, 2), len(belts) - 1)]
    return Changes(remove=tuple((b.x, b.y) for b in gap))


def _interrupt(chain, ore, obstacles: tuple[Obstacle, ...]) -> Changes | None:
    """The belt stops before the obstacles and goes on behind them. None unless
    they cover belts only, in a straight piece with a belt before and after."""
    belts = _named(chain, "transport-belt")
    covered = {t for o in obstacles for t in o.tiles()}
    hit = [i for i, b in enumerate(belts) if (b.x, b.y) in covered]
    others = _tiles(chain) - {(b.x, b.y) for b in belts}
    if not hit or covered & (others | _ore_tiles(ore)) or hit[0] == 0 or hit[-1] == len(belts) - 1:
        return None
    if any(not 0 <= n < SIZE for t in covered for n in t):
        return None
    if len({b.direction for b in belts[hit[0] - 1:hit[-1] + 2]}) > 1:
        return None
    return Changes(remove=tuple((belts[i].x, belts[i].y) for i in hit), obstacles=obstacles)


def tree_in_way(rng, chain, ore):
    belts = _named(chain, "transport-belt")
    if len(belts) < 3:
        return None
    belt = rng.choice(belts[1:-1])
    return _interrupt(chain, ore, (Obstacle("tree", belt.x, belt.y),))


def water_between(rng, chain, ore):
    belts = _named(chain, "transport-belt")
    if len(belts) < 3:
        return None
    belt = rng.choice(belts[1:-1])
    (ax, ay), (cx, cy) = STEP[belt.direction], STEP[(belt.direction + 2) % 8]
    along, one_side, other_side = rng.randint(1, 2), rng.randint(0, 3), rng.randint(0, 3)
    return _interrupt(chain, ore, tuple(
        Obstacle("water", belt.x + i * ax + j * cx, belt.y + i * ay + j * cy)
        for i in range(along) for j in range(-one_side, other_side + 1)))


def cliff_between(rng, chain, ore):
    options = []
    for x in range(2, SIZE, 4):
        for y in range(2, SIZE, 4):
            for direction, across in ((NORTH, (EAST, WEST)), (EAST, (NORTH, SOUTH))):
                changes = _interrupt(chain, ore, (Obstacle("cliff", x, y, direction),))
                if changes and next(p for p in chain if (p.x, p.y) == changes.remove[0]).direction in across:
                    options.append(changes)
    return rng.choice(options) if options else None


def no_fault(rng, chain, ore):
    return Changes()


# What the viewer reads. None of these names may ever reach the player.
FAULTS: dict[Callable, str] = {
    drill_turned: "the drill points the wrong way",
    belt_reversed: "the belt runs backwards",
    inserter_turned: "an inserter points the wrong way",
    coal_gone: "a machine is out of coal",
    ore_gone: "the ore under the drill is gone",
    chest_full: "the chest is full",
    belt_short: "the belt stops before the inserter",
    no_inserter: "the belt runs into a machine or chest, without inserter",
    inserter_moved: "an inserter stands in the wrong place",
    belt_gap: "a gap in the belt",
    tree_in_way: "a tree is in the way",
    water_between: "water is in the way",
    cliff_between: "a cliff is in the way",
    no_fault: "nothing is wrong",
}
BY_NAME = {f.__name__: f for f in FAULTS}
DESCRIPTION = {f.__name__: text for f, text in FAULTS.items()}
WITH_OBSTACLE = ("tree_in_way", "water_between", "cliff_between")
NAMES = tuple(BY_NAME)


def generate(seed: int, fault: str | None = None, step: int = 2) -> Situation:
    """The same arguments always give the same situation. `step` follows L1:
    in step 1 there is nothing from nature on the field, in step 2 there is."""
    rng = random.Random(seed)
    allowed = [n for n in NAMES if step > 1 or n not in WITH_OBSTACLE]
    chosen = rng.choice(allowed)  # also when it is given: the rest stays the same
    fault = fault or chosen
    if fault not in allowed:
        raise ValueError(f"no fault {fault!r} in step {step}")
    product = rng.choice(list(chains.PRODUCTS))
    changes = None
    while changes is None:  # until the shape can have this fault
        chain = random_chain(rng, product)
        ore = _patch(rng, chains.PRODUCTS[product], chain[0])
        changes = BY_NAME[fault](rng, chain, ore)
    ore = changes.ore or ore
    warm = rng.choice([0, 1800, 3600, 5400])
    covered = {t for o in changes.obstacles for t in o.tiles()}
    # One tile around it too: the game puts no cliff right beside water.
    covered |= {(x + i, y + j) for x, y in covered for i in (-1, 0, 1) for j in (-1, 0, 1)}
    used = _tiles(chain) | _tiles(changes.build) | _ore_tiles(ore) | covered
    return Situation(seed, fault, product, chain, ore, changes,
                     _scenery(rng, used) if step > 1 else (), 0 if changes.cold else warm)


def _scenery(rng: random.Random, used: set[Tile]) -> tuple[Obstacle, ...]:
    """Without this, a tree in sight would always mean that it is the fault."""
    if rng.random() < 0.5:
        return ()
    spots = {(rng.randrange(SIZE), rng.randrange(SIZE)) for _ in range(rng.randint(2, 12))} - used
    return tuple(Obstacle(rng.choice(["tree", "water"]), x, y) for x, y in sorted(spots))


# --- in the game ------------------------------------------------------------------

def _must(result, what: object) -> None:
    if not result.ok:
        raise GameError(f"{what}: {result.reason}")


def stage(w: World, s: Situation) -> None:
    """Builds the chain, lets it work for a while, breaks it, and waits until the
    fault shows."""
    w.reset(list(s.ore))
    for o in s.scenery:
        _must(w.add_obstacle(o.kind, o.x, o.y, o.direction), o)
    chains.build(w, 0, 0, list(s.chain))
    w.run(s.warm_ticks)
    for x, y in s.changes.remove:
        _must(w.remove(x, y), (x, y))
    for o in s.changes.obstacles:
        _must(w.add_obstacle(o.kind, o.x, o.y, o.direction), o)
    if s.changes.build:
        chains.build(w, 0, 0, list(s.changes.build))
    if s.changes.fill_chest:
        _must(w.insert(*s.chest, s.product, 10_000), "filling the chest")
    w.run(SHOW_TICKS)
