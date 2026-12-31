"""Belt balancers: drawings, and a rig that measures what each one does.

    python -m game.balancers            # every design in a few telling cases
    python -m game.balancers every      # every way to open and close the belts
    python -m game.balancers every "2 to 3 even"    # the same for some designs only
    python -m game.balancers uneven     # inputs that differ, from burner inserters
    python -m game.balancers jams       # do the loops start again after a blockade
    python -m game.balancers random     # what 200 random piles of parts do
    python -m game.balancers colours    # reach, speed and cost of all belts

Items come in at the top and leave at the bottom. In a drawing:
    v ^ < >   belt            S s   left and right half of a splitter
    U u       underground entrance and exit, going south
    N n, E e, W w   the same, going north, east and west
"""

from __future__ import annotations

import itertools
import random
import sys
from dataclasses import dataclass, field

from game import rig
from game.chains import Part, Tile
from game.world import EAST, NORTH, SOUTH, WEST, GameError, World

ARROWS = {"v": SOUTH, "^": NORTH, "<": WEST, ">": EAST}
UNDERGROUNDS = {"U": SOUTH, "N": NORTH, "E": EAST, "W": WEST}


@dataclass(frozen=True)
class Design:
    rows: tuple[str, ...]
    inputs: tuple[int, ...]   # columns
    outputs: tuple[int, ...]
    # Splitters that serve one side first: {(x, y): {"output_priority": "right"}}.
    priority: dict = field(default_factory=dict)

    @property
    def size(self) -> tuple[int, int]:
        return len(self.rows[0]), len(self.rows)

    def parts(self) -> list[tuple[Part, str | None]]:
        """Every building, with "entrance" or "exit" for an underground belt."""
        found = []
        for y, row in enumerate(self.rows):
            for x, c in enumerate(row):
                if c in ARROWS:
                    found.append((Part("transport-belt", x, y, direction=ARROWS[c]), None))
                elif c == "S":
                    if row[x + 1:x + 2] != "s":
                        raise ValueError(f"half a splitter at {x}, {y}")
                    found.append((Part("splitter", x, y, direction=SOUTH), None))
                elif c.upper() in UNDERGROUNDS:
                    found.append((Part("underground-belt", x, y, direction=UNDERGROUNDS[c.upper()]),
                                  "entrance" if c.isupper() else "exit"))
                elif c not in ".s":
                    raise ValueError(f"unknown part {c!r}")
        return found

    def cost(self, w: World) -> float:
        names = [part.name for part, _ in self.parts()]
        price = w.raw_material(sorted(set(names)))
        return sum(price[name] for name in names)


# No balancer at all, to compare with and to check the rig itself.
PLAIN = Design(("v",), (0,), (0,))
# Splits the belt in two, and lets each half fill one lane from its own side.
LANES = Design(("Ss.",
                "v>v",
                ">v<"), (0,), (1,))
TWO = Design(("Ss",), (0, 1), (0, 1))
# Lets the two inner belts change places. The outer left one dives under the detour.
_SWAP = ("UUvv",
         "v<<v",
         "vu.v",
         "v>vv",
         ">vvv",
         "uvvv")
_PAIRS = ("SsSs",)
FOUR = Design(_PAIRS + _SWAP + _PAIRS, (0, 1, 2, 3), (0, 1, 2, 3))
FOUR_FULL = Design(_PAIRS + _SWAP + _PAIRS + _SWAP + _PAIRS, (0, 1, 2, 3), (0, 1, 2, 3))
TWO_ONE = Design(("Ss",), (0, 1), (0,))
ONE_TWO = Design(("Ss",), (0,), (0, 1))
FOUR_TWO = Design(("SsSs",
                   ".Ss."), (0, 1, 2, 3), (1, 2))
TWO_FOUR = Design((".Ss.",
                   "SsSs"), (1, 2), (0, 1, 2, 3))
# Without a loop: the third belt meets the other two at the last splitter.
THREE_ONE_SIMPLE = Design(("Ssv",
                           ".Ss"), (0, 1, 2), (1,))
# As 4 to 1, but what is left over goes round and takes the place of input 4.
_THREE_ONE = ("vvvv<",
              "SsSs^",
              ".Ss.^",
              ".v>>^")
THREE_ONE_LOOP = Design(_THREE_ONE, (0, 1, 2), (1,))
# Only what the output cannot take may go round, or the loop keeps half of it.
THREE_ONE = Design(_THREE_ONE, (0, 1, 2), (1,), {(1, 2): {"output_priority": "right"}})
# The mirror image: as 1 to 4, and output 4 goes back to the start.
_ONE_THREE = (".vv<<",
              ".Ss.^",
              "SsSs^",
              "vvv>^")
ONE_THREE_LOOP = Design(_ONE_THREE, (1,), (0, 1, 2))
ONE_THREE = Design(_ONE_THREE, (1,), (0, 1, 2), {(1, 1): {"input_priority": "right"}})
# As 4 to 4, with output 4 going back to input 4. New items go before what goes
# round, or a blocked output would leave the loop in the way.
_LOOP_FIRST = {(0, 8): {"input_priority": "right"}, (2, 8): {"input_priority": "right"}}
_TWO_THREE = ("vv.v<", "SsSs^", *(row + "^" for row in _SWAP), "SsSs^", "vvv>^")
TWO_THREE_LOOP = Design(_TWO_THREE, (0, 1), (0, 1, 2))
TWO_THREE = Design(_TWO_THREE, (0, 1), (0, 1, 2), _LOOP_FIRST)
# A splitter less: the two inputs never meet, so each keeps its own side.
TWO_THREE_SMALL = Design(("vv.v<", "vvSs^", *_TWO_THREE[2:]), (0, 1), (0, 1, 2), _LOOP_FIRST)
# The mirror image: what goes out goes before what goes round.
_THREE_TWO = ("vvvv<", "SsSs^", *(row + "^" for row in _SWAP), "SsSs^", "vv.>^")
THREE_TWO_LOOP = Design(_THREE_TWO, (0, 1, 2), (0, 1))
THREE_TWO = Design(_THREE_TWO, (0, 1, 2), (0, 1), {(0, 1): {"output_priority": "right"},
                                                   (2, 1): {"output_priority": "right"}})
ONE_FOUR = Design(TWO_FOUR.rows, (1,), (0, 1, 2, 3))
# Through the whole 4 to 4: two neighbours can then fill any two outputs.
FOUR_TWO_FULL = Design(FOUR.rows, (0, 1, 2, 3), (0, 2))
TWO_FOUR_FULL = Design(FOUR.rows, (0, 2), (0, 1, 2, 3))
# These also share evenly with outputs shut or inputs empty. Behind every output is
# a splitter that serves the output first; what a shut one refuses goes back to
# the start and is shared out again. For inputs the other way round: a splitter
# takes the real input first, and an empty one is filled up from the loop.
# The drawings come from a program that placed the splitters and laid the belts.
EVEN = {
    "1 to 3 even": Design((
        ".vv<.",
        ".Ssn.",
        "v<Ss.",
        "vSsSs",
        "vUSsv",
        "Ssv.v",
        "vSsNv",
        "vv.^v",
        "v>>^v",
        "vu..v"),
        (1,), (0, 1, 4), {
            (1, 1): {"input_priority": "right"},
            (1, 3): {"output_priority": "right"},
            (3, 3): {"output_priority": "left"},
        }),
    "3 to 1 even": Design((
        "vUv<v",
        "vSs^v",
        "Ssv^v",
        "v.vnv",
        "vuSsv",
        "vSsSs",
        "v.Ss.",
        "vv<..",
        "Ss.N.",
        "v>>^."),
        (0, 1, 4), (0,), {
            (1, 5): {"input_priority": "right"},
            (3, 5): {"input_priority": "left"},
            (0, 8): {"output_priority": "right"},
        }),
    "2 to 3 even": Design((
        "...vv.",
        "...Ss.",
        ".v<<>v",
        ".vv<<v",
        ".vSsnv",
        ".Ss>vv",
        "SsSsSs",
        "vSsUvv",
        "v.vv<v",
        "v.SsNv",
        "v..>^v",
        "v..u.v"),
        (3, 4), (0, 3, 5), {
            (1, 5): {"input_priority": "right"},
            (0, 6): {"output_priority": "right"},
            (2, 6): {"output_priority": "left"},
            (4, 6): {"input_priority": "left"},
        }),
    "3 to 2 even": Design((
        "v.U..v",
        "v..v<v",
        "v.Ss^v",
        "vv<vnv",
        "SsuSsv",
        "vvSsSs",
        "vv.Ss.",
        "vvv<>v",
        "vSs.Nv",
        "v.>>^v",
        "vv<<<<",
        "Ss...."),
        (0, 2, 5), (0, 1), {
            (0, 4): {"output_priority": "right"},
            (2, 5): {"input_priority": "right"},
            (4, 5): {"input_priority": "left"},
            (3, 6): {"output_priority": "left"},
        }),
    "1 to 4 even": Design((
        ".....v.",
        ".....v.",
        ".>>>vv.",
        ".^..Ss.",
        ".nv<<Ss",
        ".Ss.Ssv",
        "SsSsvUv",
        "vSsUvSs",
        "v.>vSsv",
        "vN.Ss.v",
        "v^<<..v",
        "v..u.uv"),
        (5,), (0, 3, 5, 6), {
            (4, 3): {"input_priority": "left"},
            (4, 5): {"output_priority": "left"},
            (0, 6): {"output_priority": "right"},
            (2, 6): {"output_priority": "left"},
            (5, 7): {"output_priority": "left"},
        }),
    "2 to 4 even": Design((
        "....Ss..",
        "....vU..",
        "..v<<...",
        "..v.v<<.",
        "..vSsu^.",
        "..SsSsn.",
        ".v<vv>v.",
        "SsSsSsSs",
        "vSsUUSsv",
        "v.vv<<.v",
        "v.Ss..Nv",
        "v..>>>^v",
        "v......v",
        "v..uu..v"),
        (4, 5), (0, 3, 4, 7), {
            (2, 5): {"input_priority": "right"},
            (4, 5): {"input_priority": "left"},
            (0, 7): {"output_priority": "right"},
            (2, 7): {"output_priority": "left"},
            (4, 7): {"output_priority": "right"},
            (6, 7): {"output_priority": "left"},
        }),
    "4 to 2 even": Design((
        "v..UU..v",
        "v......v",
        "v...v<<v",
        "v..Ss.^v",
        "v.v<>vnv",
        "vSsuuSsv",
        "SsSsSsSs",
        ".Ss..Ss.",
        ".v>>vv>v",
        ".v..SsNv",
        ".v...>^v",
        ".v.....v",
        ".>>>vv<<",
        "....Ss.."),
        (0, 3, 4, 7), (4, 5), {
            (0, 6): {"input_priority": "right"},
            (2, 6): {"input_priority": "left"},
            (4, 6): {"input_priority": "right"},
            (6, 6): {"input_priority": "left"},
            (1, 7): {"output_priority": "right"},
            (5, 7): {"output_priority": "left"},
        }),
    "4 to 4 even": Design((
        ">EUevvv..U...",
        "^>>vvvvv<<<<<",
        "^^uSsvvvv<<<^",
        "^^SsSsvSsu.^^",
        "^^.v.vSsSs.^^",
        "^^.v.Ss.v..^^",
        "^^.vv<>vv..^^",
        "^^.vU..Uv..^^",
        "^^.>>vv<<..^^",
        "^^...Ss....^^",
        "^^..uvvu...^^",
        "^n..SsSs...^^",
        "^.>EUvvvev.^^",
        "^.^<<<vSsSs^^",
        "^...u.vUSsU^^",
        "^<wSsSsW<>>^^",
        ".N.USsU.....^",
        ".^<<<>>>>>>>^",
        ".............",
        "...u..uu..u.."),
        (2, 5, 6, 9), (3, 6, 7, 10), {
            (2, 3): {"input_priority": "right"},
            (4, 3): {"input_priority": "left"},
            (6, 4): {"input_priority": "right"},
            (8, 4): {"input_priority": "left"},
            (7, 13): {"output_priority": "right"},
            (9, 13): {"output_priority": "left"},
            (3, 15): {"output_priority": "right"},
            (5, 15): {"output_priority": "left"},
        }),
}
DESIGNS = {"plain belt": PLAIN, "lanes": LANES, "2 to 2": TWO, "4 to 4": FOUR, "4 to 4 full": FOUR_FULL,
           "2 to 1": TWO_ONE, "1 to 2": ONE_TWO, "4 to 2": FOUR_TWO, "2 to 4": TWO_FOUR,
           "3 to 1 simple": THREE_ONE_SIMPLE, "3 to 1 loop": THREE_ONE_LOOP, "3 to 1": THREE_ONE,
           "1 to 3 loop": ONE_THREE_LOOP, "1 to 3": ONE_THREE,
           "1 to 4": ONE_FOUR, "2 to 3 loop": TWO_THREE_LOOP, "2 to 3": TWO_THREE, "2 to 3 small": TWO_THREE_SMALL,
           "3 to 2 loop": THREE_TWO_LOOP, "3 to 2": THREE_TWO,
           "4 to 2 full": FOUR_TWO_FULL, "2 to 4 full": TWO_FOUR_FULL, **EVEN}
LOOPS = ("3 to 1", "1 to 3", "2 to 3", "3 to 2", *EVEN)

# What can come in, and what is known about it: items per minute per lane.
SUPPLIES = {"full": (450, 450), "half": (225, 225), "left": (450, 0), "right": (0, 450), "empty": (0, 0),
            # Burner inserters on both sides of a belt, measured on a plain belt.
            "32 inserters": (450, 450), "20 inserters": (360, 360), "12 inserters": (216, 216),
            "6 inserters": (108, 108), "10 inserters, one lane": (360, 0)}
# What the inputs get when they must differ. Two full belts say nothing: a
# splitter then sends each of them on as it came (F77).
UNEVEN = ("20 inserters", "12 inserters", "6 inserters", "empty")
OUTPUTS = ("open", "blocked", "left lane blocked", "right lane blocked")
# Every input gets an item of its own, so the outputs show where it came from.
_ITEMS = ("copper-cable", "electronic-circuit", "advanced-circuit", "iron-gear-wheel")
_APART = 10      # columns between two supplies, which are up to 5 wide to either side
_CLOSE = 6       # the same for supplies by inserters, which are 5 wide
_TOP = 20        # row where every supply has become one ordinary belt
_TURNS = 4       # rows in which they come together
OUTLET = 4       # belts behind an output, before its drain
RIG_SIZE = 48, 60


def build(w: World, design: Design, x: int, y: int) -> None:
    for part, end in design.parts():
        r = w.place(part.name, x + part.x, y + part.y, part.direction, end,
                    **design.priority.get((part.x, part.y), {}))
        if not r.ok:
            raise GameError(f"{part.name} at {part.x}, {part.y}: {r.reason}")


def _belt(w: World, x: int, y: int, direction: int, name: str = "transport-belt", **options) -> None:
    r = w.place(name, x, y, direction, **options)
    if not r.ok:
        raise GameError(f"{name} at {x}, {y}: {r.reason}")


def _supply(w: World, kind: str, x: int, item: str) -> None:
    """Ends with a belt going south at (x, _TOP - 1)."""
    top = 3
    for y in range(top, _TOP):
        if not (kind == "half" and y == top + 1):
            _belt(w, x, y, SOUTH)
    if kind == "full":
        rig.supply(w, x, top, SOUTH, item)
    elif kind == "half":
        # The splitter gives every other item to a drain.
        rig.supply(w, x, top, SOUTH, item)
        _belt(w, x, top + 1, SOUTH, "splitter")
        _belt(w, x + 1, top + 2, SOUTH)
        rig.drain(w, x + 1, top + 2, SOUTH)
    elif kind in ("left", "right"):
        # From the side onto a belt: that only ever fills the nearest lane.
        side, direction = (1, WEST) if kind == "left" else (-1, EAST)
        _belt(w, x + side, top + 1, direction)
        rig.supply(w, x + side, top + 1, direction, item)
    elif "inserters" in kind:
        _inserters(w, int(kind.split()[0]), x, top, item, 1 if kind.endswith("one lane") else 2)
    elif kind != "empty":
        raise ValueError(f"unknown supply {kind!r}")


def _inserters(w: World, number: int, x: int, top: int, item: str, sides: int = 2) -> None:
    """Burner inserters along the belt at x, each with a chest that never runs
    empty. They have nuclear fuel; rig.refuel() gives them more."""
    for i in range(number):
        side, direction = (1, WEST) if i % 2 and sides == 2 else (-1, EAST)
        spot = x + side, top + i // sides
        _belt(w, *spot, direction, "burner-inserter")
        w.insert(*spot, "nuclear-fuel", 1)
        rig.endless_supply(w, x + 2 * side, spot[1], item)


def _feed(w: World, inputs: list[Tile], starts: list[int], supplies: list[str]) -> None:
    """Every supply comes down in its column of `starts` and goes to its input."""
    n = len(inputs)
    for i, (kind, (column, y), at) in enumerate(zip(supplies, inputs, starts)):
        # They come together without crossing: who goes the same way from
        # further out turns lower.
        if at < column:
            turn = y - sum(starts[j] < inputs[j][0] for j in range(i))
        else:
            turn = y - sum(starts[j] > inputs[j][0] for j in range(i + 1, n))
        _supply(w, kind, at, _ITEMS[i])
        for row in range(_TOP, turn):
            _belt(w, at, row, SOUTH)
        step, direction = (1, EAST) if at < column else (-1, WEST)
        for x in range(at, column, step):
            _belt(w, x, turn, direction)
        for row in range(turn, y + 1):
            _belt(w, column, row, SOUTH)


def install(w: World, design: Design, supplies: list[str], blocked: tuple[int, ...] = ()) -> list[Tile]:
    """Builds the design with free supplies and drains that keep it running, from
    the top of `w`. Returns the first belt tile of every output; `blocked` ones,
    counted from 0, get no drain. Inserters stop when their fuel is gone."""
    x, y = 1, _TOP + _TURNS
    build(w, design, x, y)
    _feed(w, [(x + c, y - 1) for c in design.inputs], [3 + _CLOSE * i for i in range(len(supplies))], supplies)
    y += design.size[1]
    for i, column in enumerate(design.outputs):
        for row in range(y, y + OUTLET):
            _belt(w, x + column, row, SOUTH)
        if i not in blocked:
            rig.drain(w, x + column, y + OUTLET - 1, SOUTH)
    return [(x + column, y) for column in design.outputs]


def width_of(design: Design) -> int:
    """Columns that install() takes."""
    return max(1 + design.size[0], 1 + _CLOSE * len(design.inputs))


def height_of(design: Design) -> int:
    """Rows that install() takes, drains included."""
    return _TOP + _TURNS + design.size[1] + OUTLET + 3


def flow_of(looks: list[dict], inputs: int) -> tuple[float, ...]:
    """Items per minute from each input, from many looks at a belt that never stands still."""
    return tuple(sum(look["contents"].get(item, 0) for look in looks) / len(looks) * rig.BELT_SPEED
                 for item in _ITEMS[:inputs])


def fair_shares(limits: list[float], total: float) -> list[float]:
    """The most even way to share out `total`: everyone the same, except who
    cannot have that much; the others share what is left."""
    shares, left = [0.0] * len(limits), total
    order = sorted(range(len(limits)), key=lambda i: limits[i])
    for done, i in enumerate(order):
        shares[i] = min(limits[i], left / (len(order) - done))
        left -= shares[i]
    return shares


@dataclass(frozen=True)
class Outcome:
    """What a balancer did, in items per minute; the three scores run from 0 to 1.
    Nothing in here depends on how it is built."""
    flow: tuple[tuple[float, ...], ...]   # flow[output][input]
    supplied: tuple[float, ...]           # what each input offers
    room: tuple[float, ...]               # what each output can take
    lanes: tuple[dict | None, ...]        # per output; None where it is not measured

    @property
    def taken(self) -> list[float]:
        return [sum(row[i] for row in self.flow) for i in range(len(self.supplied))]

    @property
    def given(self) -> list[float]:
        return [sum(row) for row in self.flow]

    @property
    def total(self) -> float:
        return sum(self.given)

    @property
    def possible(self) -> float:
        return min(sum(self.supplied), sum(self.room))

    @property
    def throughput(self) -> float:
        return min(1.0, self.total / self.possible) if self.possible else 1.0

    def _evenness(self, amounts: list[float], limits: tuple[float, ...]) -> float:
        # The part of the flow that is where it should be if all of it was shared evenly.
        if not self.total:
            return 0.0
        fair = fair_shares(list(limits), self.total)
        return min(1.0, sum(map(min, amounts, fair)) / self.total)

    @property
    def even_inputs(self) -> float:
        return self._evenness(self.taken, self.supplied)

    @property
    def even_outputs(self) -> float:
        return self._evenness(self.given, self.room)


def measure(w: World, design: Design, supplies: list[str], outputs: list[str] | None = None, **times) -> Outcome:
    """Builds the design on an empty field and measures it, see measure_built()."""
    w.reset()
    x, y = RIG_SIZE[0] // 2 - 2, _TOP + _TURNS
    build(w, design, x, y)
    return measure_built(w, [(x + c, y - 1) for c in design.inputs],
                         [(x + c, y + design.size[1]) for c in design.outputs], supplies, outputs, **times)


def measure_built(w: World, inputs: list[Tile], outputs: list[Tile], supplies: list[str],
                  kinds: list[str] | None = None, warm_up: int = rig.MINUTE, ticks: int = rig.MINUTE,
                  jam: int = 0, lanes: bool = True) -> Outcome:
    """Measures whatever stands between the inputs and the outputs, n to m, with n
    and m at most 4. `w` must be a World of RIG_SIZE.

    `inputs` are the last tiles before it, on one row and at least 23 tiles from
    the top, `outputs` the first ones behind it. This puts the belts there; items
    go south. `supplies` says what comes in (see SUPPLIES), `kinds` which outputs
    are open (see OUTPUTS).
    The warm-up is not counted: with a blocked output everything first fills up.
    With `jam`, all outputs first stay shut for that many ticks. Without `lanes` it is
    faster and knows nothing per lane."""
    kinds = kinds or ["open"] * len(outputs)
    if len(supplies) != len(inputs) or len(kinds) != len(outputs):
        raise ValueError("one supply per input and one kind per output")
    n = len(inputs)
    if [x for x, _ in inputs] != sorted(x for x, _ in inputs):
        raise ValueError("inputs go from west to east")
    starts = [RIG_SIZE[0] // 2 + round((i - (n - 1) / 2) * _APART) if n > 1 else inputs[0][0] for i in range(n)]
    _feed(w, inputs, starts, supplies)
    chests, watched, last = {}, {}, {}
    for i, (kind, (column, y)) in enumerate(zip(kinds, outputs)):
        end = y + 4
        for row in range(y, end):
            _belt(w, column, row, SOUTH)
        watched[i] = {(column, row) for row in range(y, end - 1)}
        last[i] = column, end - 1
        if kind == "open":
            chests[i] = rig.counting_drain(w, column, end - 1, SOUTH)
        elif kind != "blocked":
            # Beside an underground entrance only half of the tile is belt, so
            # only one lane can go on. Going the other way it is the other lane.
            step, direction = (2, EAST) if kind == "left lane blocked" else (-2, WEST)
            _belt(w, column, end, direction, "underground-belt", underground="entrance")
            _belt(w, column + step, end, direction, "underground-belt", underground="exit")
            chests[i] = rig.counting_drain(w, column + step, end, direction)
    if jam:
        for tile in last.values():
            w.remove(*tile)
        w.run(jam)
        for tile in last.values():
            _belt(w, *tile, SOUTH)

    def counts() -> dict[int, list[int]]:
        inside = {(e["x"], e["y"]): e["contents"] for e in w.state() if e["name"] == "steel-chest"}
        return {i: [inside[chest].get(item, 0) for item in _ITEMS[:n]] for i, chest in chests.items()}

    while warm_up > 0:
        w.run(min(warm_up, 3 * rig.MINUTE))
        warm_up -= 3 * rig.MINUTE
        for chest in chests.values():
            w.empty_chest(*chest)  # a full chest would block too
    before, looks, passed = counts(), {i: [] for i in watched}, 0
    while passed < ticks:
        step = min(rig.LOOK_EVERY, ticks - passed) if lanes else ticks
        w.run(step)
        passed += step
        for e in w.state() if lanes else ():
            for i, tiles in watched.items():
                if (e["x"], e["y"]) in tiles:
                    looks[i].append(e)
    after = counts()
    room = {"open": rig.FULL_BELT, "blocked": 0}
    return Outcome(
        flow=tuple(tuple((b - a) * rig.MINUTE / ticks for a, b in zip(before[i], after[i])) if i in chests else (0.0,) * n
                   for i in range(len(kinds))),
        supplied=tuple(sum(SUPPLIES[s]) for s in supplies),
        room=tuple(room.get(kind, rig.FULL_LANE) for kind in kinds),
        # A belt that stands still has a density but no flow.
        lanes=tuple(rig.lane_flow(looks[i]) if lanes and kind == "open" else None for i, kind in enumerate(kinds)))


CASES = {
    "plain belt": [(["full"], None), (["left"], None)] + [
        ([s], [f"{o} lane blocked"]) for s in ("full", "left", "right") for o in ("left", "right")],
    "lanes": [(["full"], None), (["left"], None), (["right"], None), (["half"], None),
              (["full"], ["left lane blocked"]), (["full"], ["right lane blocked"]),
              (["left"], ["left lane blocked"]), (["left"], ["right lane blocked"])],
    "2 to 2": [(["full", "full"], None), (["full", "empty"], None), (["half", "empty"], None), (["full", "half"], None),
               (["left", "empty"], None), (["left", "right"], None), (["full", "full"], ["open", "blocked"]),
               (["full", "empty"], ["blocked", "open"])],
}
_FOURS = [(["full"] * 4, None), (["full", "empty", "empty", "empty"], None), (["empty", "empty", "full", "empty"], None),
          (["full", "full", "empty", "empty"], None), (["full", "empty", "full", "empty"], None),
          (["full", "half", "empty", "half"], None), (["full", "full", "full", "half"], None),
          (["left", "empty", "empty", "empty"], None),
          (["full"] * 4, ["open", "blocked", "blocked", "blocked"]), (["full"] * 4, ["open", "open", "open", "blocked"]),
          (["full"] * 4, ["blocked", "open", "open", "blocked"]),
          (["full", "full", "empty", "empty"], ["open", "open", "blocked", "blocked"]),
          (["full", "full", "empty", "empty"], ["blocked", "open", "blocked", "open"]),
          (["full", "empty", "full", "empty"], ["open", "blocked", "open", "blocked"])]
_THREE_ONES = [(["full"] * 3, None), (["full", "full", "empty"], None), (["full", "empty", "empty"], None),
               (["empty", "empty", "full"], None), (["empty", "half", "full"], None), (["half"] * 3, None),
               (["half", "half", "empty"], None)]
_ONE_THREES = [(["full"], None), (["half"], None), (["left"], None), (["full"], ["open", "open", "blocked"]),
               (["full"], ["open", "blocked", "open"]), (["full"], ["open", "blocked", "blocked"]),
               (["full"], ["blocked", "blocked", "open"])]
_TWO_THREES = [(["full", "full"], None), (["full", "empty"], None), (["full", "half"], None), (["left", "left"], None),
               (["full", "full"], ["open", "open", "blocked"]), (["full", "full"], ["blocked", "open", "open"]),
               (["full", "full"], ["blocked", "blocked", "open"])]
_THREE_TWOS = [(["full"] * 3, None), (["full", "full", "empty"], None), (["empty", "full", "full"], None),
               (["full", "empty", "empty"], None), (["half"] * 3, None), (["full"] * 3, ["open", "blocked"])]
CASES |= {
    "4 to 4": _FOURS, "4 to 4 full": _FOURS,
    "2 to 1": [(["full", "full"], None), (["full", "half"], None), (["full", "empty"], None), (["half", "half"], None)],
    "1 to 2": [(["full"], None), (["half"], None), (["full"], ["open", "blocked"])],
    "4 to 2": [(["full"] * 4, None), (["full", "full", "empty", "empty"], None), (["full", "empty", "full", "empty"], None),
               (["half"] * 4, None), (["full", "half", "empty", "empty"], None), (["full"] * 4, ["open", "blocked"])],
    "2 to 4": [(["full", "full"], None), (["full", "empty"], None), (["full", "half"], None),
               (["full", "full"], ["open", "open", "blocked", "blocked"]),
               (["full", "full"], ["open", "blocked", "open", "blocked"])],
    "1 to 4": [(["full"], None), (["half"], None), (["left"], None), (["full"], ["open", "blocked", "open", "open"]),
               (["full"], ["blocked", "blocked", "blocked", "open"])],
    "3 to 1 simple": _THREE_ONES, "3 to 1 loop": _THREE_ONES, "3 to 1": _THREE_ONES,
    "1 to 3 loop": _ONE_THREES, "1 to 3": _ONE_THREES,
    "2 to 3 loop": _TWO_THREES, "2 to 3": _TWO_THREES, "2 to 3 small": _TWO_THREES, "3 to 2 loop": _THREE_TWOS, "3 to 2": _THREE_TWOS}
CASES |= {"4 to 2 full": CASES["4 to 2"], "2 to 4 full": CASES["2 to 4"]}
CASES |= {name: CASES[name.removesuffix(" even")] for name in EVEN}


def settling(name: str) -> int:
    """Ticks before a design does what it keeps on doing. A big loop with an empty
    input takes up to 15 minutes; its outputs are even long before that."""
    return (15 if name in EVEN else 5) * rig.MINUTE


def report(w: World) -> None:
    for name, design in DESIGNS.items():
        width, height = design.size
        print(f"\n{name}: {width} x {height} tiles, {design.cost(w):.0f} raw material")
        for supplies, kinds in CASES[name]:
            kinds = kinds or ["open"] * len(design.outputs)
            r = measure(w, design, supplies, kinds, warm_up=settling(name))
            lanes = " ".join(f"{one['left']:.0f}+{one['right']:.0f}" if one else "-" for one in r.lanes)
            print(f"  {'/'.join(supplies):26} -> {'/'.join(kinds):34} taken {_numbers(r.taken):16} "
                  f"given {_numbers(r.given):16} lanes {lanes:32} throughput {r.throughput:.2f} "
                  f"even in {r.even_inputs:.2f} out {r.even_outputs:.2f}")


def _numbers(amounts: list[float]) -> str:
    return " ".join(f"{n:.0f}" for n in amounts)


def every_case(design: Design) -> list[tuple[list[str], list[str]]]:
    """Every choice of full and empty inputs with every choice of open and blocked outputs."""
    return [(list(ins), list(outs))
            for ins in itertools.product(("full", "empty"), repeat=len(design.inputs)) if "full" in ins
            for outs in itertools.product(("open", "blocked"), repeat=len(design.outputs)) if "open" in outs]


def report_every(w: World, names: list[str] = ()) -> None:
    """How often each score stays under 98%, over every_case(), and the worst one."""
    for name in names or DESIGNS:
        design = DESIGNS[name]
        width, height = design.size
        cases = every_case(design)
        print(f"{name}: {width} x {height} tiles, {design.cost(w):.0f} raw material, {len(cases)} cases")
        outcomes = [(measure(w, design, *case, warm_up=settling(name), lanes=False), case) for case in cases]
        for score in ("throughput", "even_inputs", "even_outputs"):
            low = [(getattr(r, score), r, case) for r, case in outcomes if getattr(r, score) < 0.98]
            text = ""
            if low:
                worst, r, (ins, outs) = min(low, key=lambda found: found[0])
                text = (f", worst {worst:.2f}: {'/'.join(ins)} -> {'/'.join(outs)}, "
                        f"taken {_numbers(r.taken)}, given {_numbers(r.given)}")
            print(f"  {score:12} low in {len(low)}{text}", flush=True)


def report_uneven(w: World, names: list[str] = ()) -> None:
    """Inputs that all get something else, from burner inserters and never full:
    every input gets every amount once, with all outputs open and with each one shut."""
    for name in names or [n for n in DESIGNS if len(DESIGNS[n].inputs) > 1]:
        design = DESIGNS[name]
        n, m = len(design.inputs), len(design.outputs)
        shut = [None, *range(m)] if m > 1 else [None]
        outcomes = []
        for turned in range(n):
            supplies = [UNEVEN[(i + turned) % n] for i in range(n)]
            for one in shut:
                kinds = ["blocked" if i == one else "open" for i in range(m)]
                outcomes.append((measure(w, design, supplies, kinds, warm_up=settling(name), lanes=False), supplies, kinds))
        print(f"{name}: {len(outcomes)} cases")
        for score in ("throughput", "even_inputs", "even_outputs"):
            r, supplies, kinds = min(outcomes, key=lambda found: getattr(found[0], score))
            low = sum(getattr(found[0], score) < 0.97 for found in outcomes)
            print(f"  {score:12} low in {low}, worst {getattr(r, score):.2f}: {'/'.join(supplies)} -> {'/'.join(kinds)}, "
                  f"taken {_numbers(r.taken)}, given {_numbers(r.given)}", flush=True)


def report_jams(w: World, names: list[str] = LOOPS) -> None:
    """Shut for 10 minutes, then open for an hour: does it start again and keep going?"""
    for name in names:
        design = DESIGNS[name]
        for supplies in (["full"] * len(design.inputs), ["left"] * len(design.inputs)):
            for blocked in range(len(design.outputs) if len(design.outputs) > 1 else 0, -1, -1):
                kinds = ["open"] * len(design.outputs)
                if blocked:
                    kinds[blocked - 1] = "blocked"
                r = measure(w, design, supplies, kinds, jam=10 * rig.MINUTE, warm_up=60 * rig.MINUTE, lanes=False)
                print(f"{name}: {'/'.join(supplies)} -> {'/'.join(kinds)}: taken {_numbers(r.taken)}, "
                      f"given {_numbers(r.given)}, throughput {r.throughput:.2f}, even in {r.even_inputs:.2f} out {r.even_outputs:.2f}",
                      flush=True)


def report_random(w: World, tries: int = 200) -> None:
    """The floor: belts, splitters and undergrounds put down at random, 1 to 2 and 2 to 2."""
    for inputs, outputs in (((1,), (1, 2)), ((1, 2), (1, 2))):
        anything = good = 0
        for seed in range(tries):
            rng = random.Random(seed)
            w.reset()
            x, y = RIG_SIZE[0] // 2 - 2, _TOP + _TURNS
            for _ in range(12):
                name = rng.choice(["transport-belt", "splitter", "underground-belt"])
                rows = 2 if name == "splitter" else 3  # standing up it is 2 tall
                w.place(name, x + rng.randrange(4), y + rng.randrange(rows), rng.choice([NORTH, EAST, SOUTH, WEST]),
                        rng.choice(["entrance", "exit"]) if name == "underground-belt" else None)
            r = measure_built(w, [(x + c, y - 1) for c in inputs], [(x + c, y + 3) for c in outputs],
                              ["full"] * len(inputs), lanes=False)
            anything += r.total > 0
            good += min(r.throughput, r.even_inputs, r.even_outputs) > 0.98
        print(f"random, {len(inputs)} to {len(outputs)}: {anything} of {tries} let something through, {good} balance it", flush=True)


def report_colours(w: World) -> None:
    for colour in ("", "fast-", "express-"):
        belt, under, splitter = (f"{colour}{part}" for part in ("transport-belt", "underground-belt", "splitter"))
        specs = w.belt_specs(under)
        cost = w.raw_material([belt, under, splitter])
        # Four items per tile and lane, two lanes.
        print(f"{belt:24} {specs['speed'] * 8 * rig.MINUTE:.0f} per minute, dives under {specs['reach'] - 1} tiles, "
              f"raw material: belt {cost[belt]:.1f}, underground {cost[under]:.1f}, splitter {cost[splitter]:.1f}")


if __name__ == "__main__":
    from game.measuring import measuring_server
    with measuring_server() as rcon:
        reports = {"": report, "every": report_every, "uneven": report_uneven, "jams": report_jams, "random": report_random, "colours": report_colours}
        report_name, *names = sys.argv[1:] or [""]
        reports[report_name](World(rcon, width=RIG_SIZE[0], height=RIG_SIZE[1]), *([names] if names else []))
