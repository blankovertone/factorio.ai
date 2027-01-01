"""Learning task 1: from a seed to a small factory with one fault in it.

Everything here is plain data, worked out before the game is touched. `stage`
then builds the working chain, breaks it, and lets the fault show itself.
"""

from __future__ import annotations

import random
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from itertools import combinations
from typing import TYPE_CHECKING

from game import chains
from game.chains import Part, Tile
from game.world import EAST, NORTH, SOUTH, WEST, GameError, Ore, World
from tasks.parts import STEP, UNDERGROUND_REACH

if TYPE_CHECKING:
    from tasks.lands import Cut

MAX_ACTIONS = 30  # per episode
# Belts in the longest way around an obstacle. With the turn of the belt before it
# that takes 20 actions, which leaves room for mistakes and for cleaning up.
LONGEST_WAY = 18
SIZE = 32  # tiles, both ways
MARGIN = 3  # free tiles at the edge, so there is always a way around
MAX_BELT = 8
# A wide obstacle needs a longer belt, with a piece left on both sides.
BELTS = {"water_wide": (7, 13), "cliff_wide": (7, 14),
         "assembler_between": (5, 11), "assembler_row": (8, 14), "assembler_group": (5, 14)}
ASSEMBLER = 3  # tiles, both ways
# Tried this often; on a short belt it does not fit, and then the dice roll again.
WIDE_GROUP = 0.7
# After the fault appears: long enough for everything behind it to run empty
# and everything before it to fill up.
SHOW_TICKS = 3600


@dataclass(frozen=True)
class Obstacle:
    kind: str
    x: int
    y: int
    direction: int = NORTH

    def tiles(self) -> set[Tile]:
        if self.kind == "assembler":  # (x, y) is its top-left tile
            return {(self.x + i, self.y + j) for i in range(ASSEMBLER) for j in range(ASSEMBLER)}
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
    keep_free: tuple[Tile, ...] = ()  # the repair needs this room
    crowd: tuple[Obstacle, ...] = ()  # more scenery, so the room is not always on every side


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
    cut: Cut | None = field(default=None, repr=False)  # step 3: the real terrain it stands on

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


def random_chain(rng: random.Random, product: str, belts: tuple[int, int] = (0, MAX_BELT)) -> tuple[Part, ...]:
    belt = rng.randint(*belts)
    corner = belt >= 2 and rng.random() < 0.5
    drill, *rest = chains.layout(belt, corner, chains.SMELTED.get(product, 0))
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
    """No fault any more (DEC-40), but every seed keeps its situation. Two free
    tiles in line on at least one side; the other sides may be taken."""
    x, y = chain[-1].x, chain[-1].y
    taken = _tiles(chain) | _ore_tiles(ore)
    sides = [((x + dx, y + dy), (x + 2 * dx, y + 2 * dy)) for dx, dy in STEP.values()]
    free = [side for side in sides if not taken.intersection(side)]
    if not free:
        return None
    rng.shuffle(free)
    crowd = tuple(Obstacle(rng.choice(["tree", "water"]), *rng.choice(side)) for side in free[1:] if rng.random() < 0.5)
    return Changes(fill_chest=True, keep_free=free[0], crowd=crowd)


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
    # Two furnaces face each other over two tiles: on the other one it still works.
    i, (ax, ay) = chain.index(inserter), STEP[inserter.direction]
    if (x - ax, y - ay) in chain[i - 1].tiles() and (x + ax, y + ay) in chain[i + 1].tiles():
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


def _way_around(chain, covered: set[Tile], hit: list[Part]) -> tuple[Tile, ...] | None:
    """The shortest free way for a belt from one side of the obstacle to the
    other. None if there is none that is short enough."""
    belts = _named(chain, "transport-belt")
    first, last = belts.index(hit[0]) - 1, belts.index(hit[-1]) + 1
    start, end = (belts[first].x, belts[first].y), (belts[last].x, belts[last].y)
    taken = _tiles(chain) | covered
    came_from, queue = {start: None}, deque([start])
    while queue:
        x, y = tile = queue.popleft()
        if tile == end:
            break
        for dx, dy in STEP.values():
            t = x + dx, y + dy
            if t not in came_from and all(0 <= n < SIZE for n in t) and (t == end or t not in taken):
                came_from[t] = tile
                queue.append(t)
    way, tile = [], came_from.get(end)
    while tile and tile != start:
        way.append(tile)
        tile = came_from[tile]
    return tuple(way) if 0 < len(way) <= LONGEST_WAY else None


def _interrupt_wide(chain, ore, obstacles: tuple[Obstacle, ...]) -> Changes | None:
    """Like _interrupt, for what an underground belt cannot cross."""
    changes = _interrupt(chain, ore, obstacles)
    if not changes or len(changes.remove) < UNDERGROUND_REACH:
        return None
    hit = [p for p in chain if (p.x, p.y) in changes.remove]
    way = _way_around(chain, {t for o in obstacles for t in o.tiles()}, hit)
    return replace(changes, keep_free=way) if way else None


def water_wide(rng, chain, ore):
    belts = _named(chain, "transport-belt")
    along = rng.randint(UNDERGROUND_REACH, 8)
    if len(belts) < along + 2:
        return None
    belt = belts[rng.randint(1, len(belts) - along - 1)]
    (ax, ay), (cx, cy) = STEP[belt.direction], STEP[(belt.direction + 2) % 8]
    one_side, other_side = rng.randint(0, 6), rng.randint(0, 6)
    return _interrupt_wide(chain, ore, tuple(
        Obstacle("water", belt.x + i * ax + j * cx, belt.y + i * ay + j * cy)
        for i in range(along) for j in range(-one_side, other_side + 1)))


def cliff_wide(rng, chain, ore):
    """Cliffs one behind the other in the direction of the belt, in one or two
    rows. A row is 2 or 3 tiles across and each cliff 4 or 5 along."""
    long, rows = rng.randint(1, 3), rng.randint(1, 2)
    options = []
    for x in range(2, SIZE, 4):
        for y in range(2, SIZE, 4):
            for direction, across in ((NORTH, (NORTH, SOUTH)), (EAST, (EAST, WEST))):
                cells = [(i, j) if direction == EAST else (j, i) for i in range(long) for j in range(rows)]
                changes = _interrupt_wide(chain, ore, tuple(
                    Obstacle("cliff", x + 4 * i, y + 4 * j, direction) for i, j in cells))
                if changes and next(p for p in chain if (p.x, p.y) == changes.remove[0]).direction in across:
                    options.append(changes)
    return rng.choice(options) if options else None


def _assembler_on(rng, belt: Part) -> Obstacle:
    """One that begins on this belt, seen in the direction of travel."""
    dx, dy = STEP[belt.direction]
    aside = rng.randrange(ASSEMBLER)
    # Against the direction of travel its top-left tile is the last one.
    x = belt.x - (ASSEMBLER - 1 if dx < 0 else 0 if dx else aside)
    y = belt.y - (ASSEMBLER - 1 if dy < 0 else 0 if dy else aside)
    return Obstacle("assembler", x, y)


def _next_to(rng, group: list[Obstacle]) -> Obstacle | None:
    """Against one of the group, shifted along that side, so the edge has steps."""
    other, side, shift = rng.choice(group), rng.choice((-ASSEMBLER, ASSEMBLER)), rng.choice((-2, -1, 1, 2))
    dx, dy = (side, shift) if rng.random() < 0.5 else (shift, side)
    new = replace(other, x=other.x + dx, y=other.y + dy)
    return None if any(new.tiles() & o.tiles() for o in group) else new


def assembler_between(rng, chain, ore):
    return _interrupt(chain, ore, (_assembler_on(rng, rng.choice(_named(chain, "transport-belt"))),))


def assembler_row(rng, chain, ore):
    belt = rng.choice(_named(chain, "transport-belt"))
    (dx, dy), first = STEP[belt.direction], _assembler_on(rng, belt)
    return _interrupt_wide(chain, ore, (first, replace(first, x=first.x + ASSEMBLER * dx, y=first.y + ASSEMBLER * dy)))


def assembler_group(rng, chain, ore):
    """Two to four against each other, each shifted: no rectangle. About half
    are too wide for an underground belt, and all have a way around."""
    number, wide = rng.randint(2, 4), rng.random() < WIDE_GROUP
    for _ in range(30):  # four or wide fits less often, so more than one try
        group = [_assembler_on(rng, rng.choice(_named(chain, "transport-belt")))]
        while len(group) < number:
            if new := _next_to(rng, group):
                group.append(new)
        changes = _around_group(chain, ore, tuple(group))
        if changes and (len(changes.remove) >= UNDERGROUND_REACH) == wide:
            return changes
    return None


def _around_group(chain, ore, group: tuple[Obstacle, ...]) -> Changes | None:
    changes = _interrupt(chain, ore, group)
    if not changes:
        return None
    belts = _named(chain, "transport-belt")
    hit = [p for p in belts if (p.x, p.y) in changes.remove]
    if belts.index(hit[-1]) - belts.index(hit[0]) >= len(hit):
        return None  # twice in the way
    way = _way_around(chain, {t for o in group for t in o.tiles()}, hit)
    return replace(changes, keep_free=way) if way else None


def _beside(rng, chain, ore) -> tuple[Obstacle, ...]:
    """One to three assemblers close to a chain that they do not touch: one in
    sight must not always mean that it is in the way."""
    taken, found = _tiles(chain) | _ore_tiles(ore), []
    for _ in range(rng.randint(1, 3)):
        near = [o for x, y in sorted(_tiles(chain)) for i in range(-5, 4) for j in range(-5, 4)
                if not (o := Obstacle("assembler", x + i, y + j)).tiles() & taken
                and 0 <= o.x <= SIZE - ASSEMBLER and 0 <= o.y <= SIZE - ASSEMBLER]
        found.append(rng.choice(near))
        taken |= found[-1].tiles()
    return tuple(found)


def no_fault(rng, chain, ore):
    return Changes()


# What the viewer reads. None of these names may ever reach the player.
FAULTS: dict[Callable, str] = {
    drill_turned: "the drill points the wrong way",
    belt_reversed: "the belt runs backwards",
    inserter_turned: "an inserter points the wrong way",
    coal_gone: "a machine is out of coal",
    ore_gone: "the ore under the drill is gone",
    chest_full: "the chest is full, which is fine",
    belt_short: "the belt stops before the inserter",
    no_inserter: "the belt runs into a machine or chest, without inserter",
    inserter_moved: "an inserter stands in the wrong place",
    belt_gap: "a gap in the belt",
    tree_in_way: "a tree is in the way",
    water_between: "water is in the way",
    cliff_between: "a cliff is in the way",
    water_wide: "wide water is in the way, the belt must go around",
    cliff_wide: "wide cliffs are in the way, the belt must go around",
    no_fault: "nothing is wrong",
}
NAMES = tuple(f.__name__ for f in FAULTS)
# Only in step 5.
OF_SOMEBODY_ELSE: dict[Callable, str] = {
    assembler_between: "an assembler of somebody else is in the way",
    assembler_row: "two assemblers of somebody else are in the way, the belt must go around",
    assembler_group: "a group of assemblers of somebody else is in the way",
}
ASSEMBLERS = tuple(f.__name__ for f in OF_SOMEBODY_ELSE)
BY_NAME = {f.__name__: f for f in (*FAULTS, *OF_SOMEBODY_ELSE)}
# Learning task 2, "build from nothing", steps 1 to 4. They go on counting after the
# steps of L1, so one number always says which situations are meant. See from_nothing.py.
L2 = {1: 6, 2: 7, 3: 8, 4: 9}
# No cliffs in step 4: real maps have none (DEC-38).
IN_THE_WAY = ("tree_in_way", "water_between", "water_wide", *ASSEMBLERS)
FROM_NOTHING: dict[int, dict[str, str]] = {
    6: {"two_gone": "two parts next to each other are missing",
        "three_gone": "three parts next to each other are missing"},
    7: {"only_drill": "only the drill and the chest are there"},
    8: {"only_chest": "only the ore and the chest are there"},
    9: {f"only_chest+{f.__name__}": f"only the ore and the chest are there, and {text}"
        for f, text in (FAULTS | OF_SOMEBODY_ELSE).items() if f.__name__ in IN_THE_WAY},
}
DESCRIPTION = {f.__name__: text for f, text in (FAULTS | OF_SOMEBODY_ELSE).items()} | {
    name: text for faults in FROM_NOTHING.values() for name, text in faults.items()}
# Doing nothing is the right answer. A full chest is a buffer: everything before it
# waits until somebody comes for the items (DEC-40).
RIGHT_AS_IS = ("no_fault", "chest_full")
# Half of the seeds with narrow water or a narrow cliff get a wide one instead.
WIDE = {"water_between": "water_wide", "cliff_between": "cliff_wide"}
WITH_OBSTACLE = ("tree_in_way", *WIDE, *WIDE.values())
# Real maps have no cliffs (DEC-38). Water that a belt could cross or go around
# lies next to the ore on almost none: narrow in 6 of 240 cases (60 maps, 4
# ores), wide in none.
NOT_REAL = (*WIDE, *WIDE.values())
# Moving the drill to other ore also turns it: that would be one repair. And two
# obstacles in one belt leave hardly any place on a real map.
NOT_TOGETHER = {frozenset(p) for p in (("drill_turned", "ore_gone"), *combinations(WITH_OBSTACLE, 2))}


def faults_in(step: int) -> list[str]:
    """What can go wrong in this step of L1. In step 4 two at once: "a+b". And
    what is missing in steps 6 to 9, those of L2."""
    if step in FROM_NOTHING:
        return list(FROM_NOTHING[step])
    if step == 5:
        return [*ASSEMBLERS, "no_fault"]
    if step == 4:
        single = [n for n in faults_in(3) if n != "no_fault"]
        return ["+".join(p) for p in combinations(single, 2) if frozenset(p) not in NOT_TOGETHER]
    return [n for n in NAMES if not (step == 1 and n in WITH_OBSTACLE or step == 3 and n in NOT_REAL)]


def generate(seed: int, fault: str | None = None, step: int = 2, product: str | None = None) -> Situation:
    """The same arguments always give the same situation. `step` follows L1:
    in step 1 there is nothing from nature on the field, in step 2 there is,
    in step 3 it stands on a piece of a real map (see real.py), and in step 4
    there are two faults on such a piece. Step 5 is the grass field again, with
    assemblers of somebody else. Steps 6 to 9 are L2, see from_nothing.py.
    Without a `product` the seed picks one of PRODUCTS; steel and bricks only
    come when they are asked for."""
    if step in FROM_NOTHING:
        from tasks import from_nothing  # it builds on this module
        return from_nothing.generate(seed, fault, step, product)
    rng = random.Random(seed)
    allowed = faults_in(step)
    # Also when it is given: the rest stays the same. The wide ones are chosen
    # with other dice, so they leave the situations without them as they were.
    chosen = rng.choice([n for n in allowed if n not in WIDE.values()])
    if chosen in WIDE and random.Random(f"wide {seed}").random() < 0.5:
        chosen = WIDE[chosen]
    fault = fault or chosen
    if fault not in allowed:
        raise ValueError(f"no fault {fault!r} in step {step}")
    drawn = rng.choice(list(chains.PRODUCTS))  # also when it is given: the other dice stay the same
    product = product or drawn
    if product not in chains.ORES:
        raise ValueError(f"no product {product!r}")
    if step in (3, 4):
        from tasks import real  # it builds on this module
        if not real.possible(fault, product):
            if product != drawn:
                raise ValueError(f"{product} has no parts for {fault}")
            product = rng.choice([p for p in chains.PRODUCTS if real.possible(fault, p)])
        return real.generate(rng, seed, fault, product)
    return on_grass(rng, seed, fault, step, product)


def on_grass(rng: random.Random, seed: int, fault: str, step: int, product: str) -> Situation:
    """This fault in a chain of a random shape on the grass field."""
    changes = None
    while changes is None:  # until the shape can have this fault
        chain = random_chain(rng, product, BELTS.get(fault, (0, MAX_BELT)))
        ore = _patch(rng, chains.ORES[product], chain[0])
        changes = BY_NAME[fault](rng, chain, ore)
    ore = changes.ore or ore
    if step == 5 and fault == "no_fault":
        changes = Changes(crowd=_beside(rng, chain, ore))
    warm = rng.choice([0, 1800, 3600, 5400])
    covered = {t for o in changes.obstacles for t in o.tiles()}
    # One tile around it too: the game puts no cliff right beside water.
    covered |= {(x + i, y + j) for x, y in covered for i in (-1, 0, 1) for j in (-1, 0, 1)}
    used = _tiles(chain) | _tiles(changes.build) | _ore_tiles(ore) | covered | set(changes.keep_free)
    crowd = tuple(o for o in changes.crowd if not o.tiles() & used)
    used |= {t for o in crowd for t in o.tiles()}
    return Situation(seed, fault, product, chain, ore, changes,
                     crowd + _scenery(rng, used) if step > 1 else (), 0 if changes.cold else warm)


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


def _clear_trees(w: World, parts: list[Part] | tuple[Part, ...]) -> None:
    ground = w.tiles()["ground"]
    for x, y in (t for p in parts for t in p.tiles()):
        while ground[y][x] == "T" and w.remove(x, y).ok:  # trees can overlap
            pass


def _stage_on_land(w: World, s: Situation) -> None:
    """The obstacle was there first, so what it covers was never built."""
    s.cut.lay(w)
    natural = {(o.x, o.y) for o in s.changes.obstacles}
    parts = [p for p in s.chain if (p.x, p.y) not in natural]
    _clear_trees(w, [*parts, *s.changes.build])
    chains.build(w, 0, 0, parts)
    w.run(s.warm_ticks)
    _break(w, s, tuple(t for t in s.changes.remove if t not in natural))


def stage(w: World, s: Situation) -> None:
    """Builds the chain, lets it work for a while, breaks it, and waits until the
    fault shows."""
    if s.cut:
        _stage_on_land(w, s)
        return
    w.reset(list(s.ore))
    for o in s.scenery:
        _must(w.add_obstacle(o.kind, o.x, o.y, o.direction), o)
    chains.build(w, 0, 0, list(s.chain))
    w.run(s.warm_ticks)
    _break(w, s, s.changes.remove, s.changes.obstacles)


def _break(w: World, s: Situation, remove: tuple[Tile, ...], obstacles: tuple[Obstacle, ...] = ()) -> None:
    for x, y in remove:
        _must(w.remove(x, y), (x, y))
    for o in obstacles:
        _must(w.add_obstacle(o.kind, o.x, o.y, o.direction), o)
    if s.changes.build:
        chains.build(w, 0, 0, list(s.changes.build))
    if s.changes.fill_chest:
        _must(w.insert(*s.chest, s.product, 10_000), "filling the chest")
    w.run(SHOW_TICKS)
