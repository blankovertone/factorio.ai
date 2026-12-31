"""Fill a rectangular ore field with drills and bring all ore to chests.

    python -m game.ore_field layouts      # each layout: ore per minute, reach, cost, time until empty
    python -m game.ore_field sizes        # the same burner layout on fields of other sizes
    python -m game.ore_field chests       # how many inserters a full belt takes
    python -m game.ore_field coal         # how long the coal lasts
    python -m game.ore_field random       # what 200 random piles of parts deliver
    python -m game.ore_field complete     # a whole field with chests, no free machines

Lines of drills run north to south, on both sides of a belt that goes south. A
plan is drawn with the top-left tile of the ore at (0, 0); parts may stick out.
"""

from __future__ import annotations

import math
import random
import sys
from collections import Counter
from dataclasses import dataclass, field

from game import rig
from game.chains import COAL, COAL_INSERTER, Part, Tile
from game.world import EAST, NORTH, SOUTH, WEST, GameError, Ore, World

BURNER, ELECTRIC = "burner-mining-drill", "electric-mining-drill"
# Ore per minute, and how many tiles past its own edge a drill mines.
RATE = {BURNER: 15, ELECTRIC: 30}
EXTRA_REACH = {BURNER: 0, ELECTRIC: 1}
SIZE = {BURNER: 2, ELECTRIC: 3}
# Drills on one side that fill one lane; more of them add nothing.
FILL_A_LANE = {drill: rig.FULL_LANE / rate for drill, rate in RATE.items()}
LAYOUTS = ("one side", "both sides", "merged", "electric dense", "electric wide")
# Room around the ore for poles, power and drills that stick out.
MARGIN = 6


@dataclass
class Plan:
    width: int
    height: int
    parts: list[Part] = field(default_factory=list)
    ends: list[Tile] = field(default_factory=list)  # last belt tile of every belt that leaves
    power: Tile | None = None

    def drills(self) -> list[Part]:
        return [p for p in self.parts if p.name in RATE]

    def reached(self) -> set[Tile]:
        """Every tile with ore that some drill can mine."""
        tiles = set()
        for d in self.drills():
            r = EXTRA_REACH[d.name]
            tiles |= {(x, y) for x in range(d.x - r, d.x + d.size + r) for y in range(d.y - r, d.y + d.size + r)}
        return {(x, y) for x, y in tiles if 0 <= x < self.width and 0 <= y < self.height}

    @property
    def rate(self) -> float:
        """Ore per minute that all drills together dig, if nothing holds them up."""
        return sum(RATE[d.name] for d in self.drills())

    def cost(self, w: World) -> float:
        names = Counter(p.name for p in self.parts)
        price = w.raw_material(sorted(names))
        return sum(price[name] * n for name, n in names.items())

    def bottom(self) -> int:
        return max(p.y + p.size for p in self.parts)

    def _belt(self, x: int, y: int, direction: int = SOUTH) -> None:
        self.parts.append(Part("transport-belt", x, y, direction=direction))


def plan(layout: str, width: int, height: int) -> Plan:
    if layout not in LAYOUTS:
        raise ValueError(f"unknown layout {layout!r}")
    if width < 1 or height < 1:
        raise ValueError("a field is at least 1 by 1")
    p = Plan(width, height)
    if layout.startswith("electric"):
        columns = _electric_lines(p, wide=layout == "electric wide")
        per_side = 0
    else:
        columns = _burner_lines(p, sides=1 if layout == "one side" else 2)
        per_side = math.ceil(height / 2)
    _leave(p, columns, int(FILL_A_LANE[BURNER] // per_side) if layout == "merged" else 1)
    return p


def _burner_lines(p: Plan, sides: int) -> list[int]:
    """A burner drill mines only the 2x2 tiles it stands on, so drills stand
    shoulder to shoulder and only the belt itself covers ore."""
    columns = []
    for x in range(0, p.width, 2 * sides + 1):
        belt = x + 2
        for y in range(0, p.height, 2):
            p.parts.append(Part(BURNER, x, y, 2, EAST, COAL))
            if sides == 2 and belt + 1 < p.width:
                p.parts.append(Part(BURNER, belt + 1, y, 2, WEST, COAL))
        for y in range(2 * math.ceil(p.height / 2)):
            p._belt(belt, y)
        columns.append(belt)
    return columns


def _electric_lines(p: Plan, wide: bool) -> list[int]:
    """An electric drill of 3x3 mines 5x5. "wide" puts them so far apart that they
    just reach everything; dense packs them, with a gap only for the poles."""
    pitch = 9 if wide else 7
    reach = 0 if wide else 2
    n = max(1, math.ceil((p.width - reach) / pitch))
    left = -((pitch * n + reach - p.width) // 2)
    columns = [left + 4 + pitch * i for i in range(n)]

    def pole(x: int, y: int) -> None:
        p.parts.append(Part("small-electric-pole", x, y))

    first = 1  # the first drill also reaches row 0
    for belt in columns:
        if wide:
            rows = [(y, y) for y in range(first, p.height + 1, 5)]
            poles = [y + 3 for y, _ in rows]
        else:
            rows = [(y, None) for y in range(first, p.height + 1, 3)]
            rows += [(None, y + d) for y in range(first, p.height + 1, 7) for d in (0, 3) if y + d <= p.height]
            poles = list(range(first + 6, p.height + 4, 7))
        for west, east in rows:
            if west is not None:
                p.parts.append(Part(ELECTRIC, belt - 3, west, 3, EAST))
            if east is not None:
                p.parts.append(Part(ELECTRIC, belt + 1, east, 3, WEST))
        for y in poles:
            pole(belt + 1, y)
        pole(belt + 1, first - 1)
        if belt != columns[-1] and pitch > 7:
            pole(belt + 6, first - 1)  # a small pole reaches 7.5 tiles
    bottom = p.bottom()  # the last pole can stand lower than the last drill
    for belt in columns:
        for y in range(first, bottom):
            p._belt(belt, y)
    p.power = columns[0] + 1, first - 3
    return columns


def _leave(p: Plan, columns: list[int], lines_per_belt: int) -> None:
    """Brings the lines out of the field. Up to `lines_per_belt` of them share one
    belt: a splitter adds the left lane to the left one and the right to the right."""
    top = p.bottom()
    lines_per_belt = max(1, lines_per_belt)
    groups = [columns[i:i + lines_per_belt] for i in range(0, len(columns), lines_per_belt)]
    bottom = top + 3 * (lines_per_belt - 1) + 4
    for trunk, *others in groups:
        splitters = set()
        for j, x in enumerate(others):
            row = top + 3 * j
            for y in range(top, row):
                p._belt(x, y)
            for xx in range(x, trunk + 1, -1):
                p._belt(xx, row, WEST)
            p._belt(trunk + 1, row)
            p.parts.append(Part("splitter", trunk, row + 1, direction=SOUTH))
            splitters.add(row + 1)
        for y in range(top, bottom):
            if y not in splitters:
                p._belt(trunk, y)
        p.ends.append((trunk, bottom - 1))


def add_chests(p: Plan, per_belt: int, sides: int = 2) -> None:
    """Ends every belt between two rows of burner inserters, each with a chest.
    With one side only, on the east, belts may be 3 tiles apart."""
    columns = sorted(x for x, _ in p.ends)
    if any(b - a < 2 * sides + 1 for a, b in zip(columns, columns[1:])):
        raise ValueError("the belts leave too close together for these chests")
    ends = []
    for x, y in p.ends:
        rows = math.ceil(per_belt / sides)
        for i in range(per_belt):
            side, direction = (1, EAST) if i % sides or sides == 1 else (-1, WEST)
            row = y + 1 + i // sides
            p.parts.append(Part("burner-inserter", x + side, row, direction=direction, coal=COAL_INSERTER))
            p.parts.append(Part("wooden-chest", x + 2 * side, row))
        for row in range(y + 1, y + 1 + rows):
            p._belt(x, row)
        ends.append((x, y + rows))
    p.ends = ends


def room_for(p: Plan) -> tuple[int, int]:
    """Width and height of the area for this plan, with 3 rows for the drains."""
    return p.width + 2 * MARGIN, p.bottom() + MARGIN + 4


def world_for(rcon, plans: list[Plan]) -> World:
    """A World with room for each of these plans."""
    width, height = (max(sizes) for sizes in zip(*map(room_for, plans)))
    return World(rcon, width=width, height=height)


def build(w: World, p: Plan, amount: int = 1000, ore: str = "iron-ore", drained: bool = True,
          endless: bool = False) -> None:
    """Empties `w`, lays down the field and builds the plan in it. The top-left ore
    tile is at (MARGIN, MARGIN). `drained`: free machines empty every belt, so
    that no chest holds up the field. `endless`: the chests never fill up, and the
    drills get nuclear fuel instead of coal."""
    w.reset([Ore(ore, MARGIN, MARGIN, p.width, p.height, amount)])
    belts = {(q.x, q.y) for q in p.parts if q.name == "transport-belt"}
    for part in p.parts:
        spot = part.x + MARGIN, part.y + MARGIN
        if endless and part.name == "wooden-chest":
            rig.endless_chest(w, *spot)
            continue
        r = w.place(part.name, *spot, part.direction)
        if not r.ok:
            raise GameError(f"{part.name} at {part.x}, {part.y}: {r.reason}")
        if part.name in RATE and (r.output[0] - MARGIN, r.output[1] - MARGIN) not in belts:
            raise GameError(f"the drill at {part.x}, {part.y} does not drop on a belt")
        if part.coal and not endless:
            r = w.insert(*spot, "coal", part.coal)
            if r.count != part.coal:
                raise GameError(f"coal in {part.name} at {part.x}, {part.y}: {r.reason}")
    if endless:
        rig.refuel(w)
    if p.power:
        rig.power(w, p.power[0] + MARGIN, p.power[1] + MARGIN)
    if drained:
        for x, y in p.ends:
            rig.drain(w, x + MARGIN, y + MARGIN, SOUTH)


def refuel(w: World, p: Plan) -> None:
    for part in p.parts:
        if part.coal:
            w.insert(part.x + MARGIN, part.y + MARGIN, "coal", part.coal)


def left_over(w: World) -> int:
    return sum(o["amount"] for o in w.ores())


@dataclass
class Flow:
    mined: float         # per minute
    lanes: list[dict]    # per belt that leaves: items per minute in "left" and "right"


def measure_flow(w: World, p: Plan, ore: str = "iron-ore", warm_up: int = 2 * rig.MINUTE,
                 ticks: int = 2 * rig.MINUTE) -> Flow:
    """What a drained field gives while there is still enough ore everywhere."""
    w.run(warm_up)
    start, looks, passed = w.produced(ore), [[] for _ in p.ends], 0
    tiles = {(x + MARGIN, y + MARGIN - back): i for i, (x, y) in enumerate(p.ends) for back in (1, 2)}
    while passed < ticks:
        step = min(rig.LOOK_EVERY, ticks - passed)
        w.run(step)
        passed += step
        for e in w.state():
            if (e["x"], e["y"]) in tiles:
                looks[tiles[e["x"], e["y"]]].append(e)
    return Flow((w.produced(ore) - start) * rig.MINUTE / ticks, [rig.lane_flow(one) for one in looks])


def measure_emptying(w: World, p: Plan, amount: int = 100) -> dict:
    """Mines the field until nothing more comes. Minutes until half, 90% and all of
    the ore that can be reached is gone, and the share that stays behind."""
    build(w, p, amount)
    everything = left_over(w)
    left, history, minute = everything, [], 0
    while True:
        w.run(rig.MINUTE)
        minute += 1
        now = left_over(w)
        history.append(everything - now)
        if now == left:
            break
        left = now
        if minute % 15 == 0:
            refuel(w, p)
    mined = everything - left
    return {"left behind": left / everything,
            **{f"{share:.0%}": next(m + 1 for m, n in enumerate(history) if n >= share * mined) for share in (0.5, 0.9, 1)}}


def _summary(w: World, name: str, p: Plan) -> None:
    area = p.width * p.height
    build(w, p)
    flow = measure_flow(w, p)
    lanes = [lane[side] / rig.FULL_LANE for lane in flow.lanes for side in ("left", "right")]
    cost = p.cost(w)
    print(f"{name}, ore {p.width}x{p.height}: {len(p.drills())} drills, {flow.mined:.0f} ore per minute (theory {p.rate:.0f}), "
          f"reach {len(p.reached()) / area:.1%}\n"
          f"  {len(p.ends)} belts leave, together {sum(lanes) / 2:.2f} full belts; lanes "
          f"{' '.join(f'{100 * a:.0f}+{100 * b:.0f}' for a, b in zip(lanes[::2], lanes[1::2]))} %\n"
          f"  raw material {cost:.0f}, {cost / flow.mined:.2f} per ore per minute", flush=True)


def report_layouts(rcon) -> None:
    plans = {name: plan(name, 30, 30) for name in LAYOUTS}
    w = world_for(rcon, list(plans.values()))
    for name, p in plans.items():
        _summary(w, name, p)
        r = measure_emptying(w, p)
        print(f"  with 100 ore per tile: half gone after {r['50%']} minutes, 90% after {r['90%']}, "
              f"all after {r['100%']}; {r['left behind']:.1%} stays behind", flush=True)
    w.reset()


def report_sizes(rcon) -> None:
    for width, height in ((10, 10), (20, 20), (30, 30), (60, 30), (30, 60), (60, 60), (30, 80), (33, 31)):
        p = plan("merged", width, height)
        w = world_for(rcon, [p])
        _summary(w, "merged", p)
        # The next field is smaller somewhere: drills left outside it would go
        # on mining and be counted too.
        w.reset()


def measure_chests(w: World, inserter: str, count: int) -> float:
    """Ore per minute that `count` inserters, on both sides of the end of a full
    belt, put in a chest each. Electric ones get free power."""
    w.reset()
    x, top = 16, 6
    rows = math.ceil(count / 2)
    for y in range(top - 3, top + rows):
        w.place("transport-belt", x, y, SOUTH)
    rig.supply(w, x, top - 3, SOUTH, "iron-ore")
    for i in range(count):
        side, direction = (1, EAST) if i % 2 else (-1, WEST)
        for name, away in ((inserter, 1), ("wooden-chest", 2)):
            r = w.place(name, x + side * away, top + i // 2, direction)
            if not r.ok:
                raise GameError(f"{name}: {r.reason}")
        if inserter == "burner-inserter":
            w.insert(x + side, top + i // 2, "coal", COAL_INSERTER)
    if inserter != "burner-inserter":
        for y in range(top, top + rows + 2, 4):
            for side in (-3, 3):
                w.place("small-electric-pole", x + side, y)
        rig.power(w, x + 4, top)

    def stored() -> int:
        return sum(e["contents"].get("iron-ore", 0) for e in w.state() if e["name"] == "wooden-chest")
    w.run(rig.MINUTE)
    before = stored()
    w.run(5 * rig.MINUTE)
    return (stored() - before) / 5


def report_chests(rcon) -> None:
    w = World(rcon, width=32, height=32)
    for inserter, counts in (("burner-inserter", (1, 2, 8, 16, 20, 22, 24, 26, 28)), ("inserter", (1, 2, 8, 14, 16, 18, 20)),
                             ("fast-inserter", (1, 2, 4, 6, 8, 10))):
        print(inserter, ", ".join(f"{n}: {measure_chests(w, inserter, n):.0f}" for n in counts), "ore per minute", flush=True)


def report_coal(rcon) -> None:
    p = plan("both sides", 10, 10)
    w = world_for(rcon, [p])
    build(w, p)
    start = w.produced("iron-ore")
    minute = 0
    while not any(e.get("status") == "no_fuel" for e in w.state()):
        w.run(rig.MINUTE // 4)
        minute += 0.25
    ore = w.produced("iron-ore") - start
    print(f"{COAL} coal per drill lasts {minute} minutes and digs {ore / len(p.drills()):.0f} ore per drill, "
          f"{ore / len(p.drills()) / COAL:.2f} ore per coal")
    w.reset()


def report_complete(rcon) -> None:
    for per_belt in (8, 16, 24, 28):
        p = plan("merged", 30, 30)
        add_chests(p, per_belt)
        w = world_for(rcon, [p])
        build(w, p, drained=False)

        def stored() -> int:
            return sum(e["contents"].get("iron-ore", 0) for e in w.state() if e["name"] == "wooden-chest")
        w.run(5 * rig.MINUTE)
        before, mined = stored(), w.produced("iron-ore")
        w.run(5 * rig.MINUTE)
        print(f"30x30 with {per_belt} burner inserters and chests on each of {len(p.ends)} belts: "
              f"{(stored() - before) / 5:.0f} ore per minute in the chests, {(w.produced('iron-ore') - mined) / 5:.0f} mined, "
              f"raw material {p.cost(w):.0f}", flush=True)
        w.reset()


def report_random(rcon, tries: int = 200) -> None:
    """The floor: 100 random parts on and around a field of 10x10."""
    w = World(rcon, width=22, height=22)
    delivered = []
    for seed in range(tries):
        rng = random.Random(seed)
        w.reset([Ore("iron-ore", MARGIN, MARGIN, 10, 10)])
        for _ in range(100):
            name = rng.choice([BURNER, "transport-belt", "burner-inserter", "wooden-chest"])
            x, y = rng.randrange(20), rng.randrange(20)
            if w.place(name, x, y, rng.choice([NORTH, EAST, SOUTH, WEST])).ok and name in (BURNER, "burner-inserter"):
                w.insert(x, y, "coal", COAL_INSERTER)
        w.run(3 * rig.MINUTE)
        delivered.append(sum(e["contents"].get("iron-ore", 0) for e in w.state() if e["name"] == "wooden-chest") / 3)
    w.reset()
    print(f"100 random parts on 10x10: on average {sum(delivered) / tries:.1f} ore per minute in chests, best {max(delivered):.0f}; "
          f"nothing at all in {delivered.count(0)} of {tries}")


REPORTS = {"layouts": report_layouts, "sizes": report_sizes, "chests": report_chests, "coal": report_coal,
           "random": report_random, "complete": report_complete}

if __name__ == "__main__":
    from game.measuring import measuring_server
    chosen = [REPORTS[name] for name in sys.argv[1:]] or list(REPORTS.values())
    with measuring_server() as rcon:
        for one in chosen:
            one(rcon)
