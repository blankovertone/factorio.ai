"""The ore field and the belt balancers, running side by side to look at.

    python -m game.showcase build      build everything, let it run 5 minutes, measure and label it
    python -m game.showcase list       the number of every part
    python -m game.showcase go 3       take spectators to part 3
    python -m game.showcase refuel     fuel for the next 4 hours
    python -m game.showcase keep       refuel every hour until Ctrl+C
    python -m game.showcase speed      how many ticks per second the game makes now
    python -m game.showcase remove     take everything away again

The server must be running already. It is `watch`, unless you give another one:
    python -m game.showcase --server field 34540 27440 build

Everything stands on the grass far to the right of game.watch and tasks.repair
show. Building freezes the whole server for a moment; after that it runs on at
normal speed, and measuring does not touch it.
"""

from __future__ import annotations

import argparse
import time
from collections.abc import Callable
from dataclasses import dataclass

from game import balancers, ore_field, rig
from game.balancers import DESIGNS, Outcome
from game.rcon import Rcon
from game.server import Server
from game.world import GameError, World

X0, Y0 = 200, -60
WIDTH = 192       # a row goes no further: right of it there is room to build by hand
TEXT_W = 24       # room for the text beside a balancer
GAP = 3           # free tiles between two rows
ORE_PER_TILE = 1_000_000  # a drill needs 185 days for its four tiles
WARM_UP = 5 * rig.MINUTE  # until the loops have settled, or nearly
LOOKS = 100


@dataclass(frozen=True)
class Field:
    title: str
    layout: str
    inserters: int   # per belt
    sides: int       # of the belt with inserters and chests

    def plan(self) -> ore_field.Plan:
        p = ore_field.plan(self.layout, 30, 30)
        ore_field.add_chests(p, self.inserters, self.sides)
        return p

    @property
    def size(self) -> tuple[int, int]:
        return ore_field.room_for(self.plan())


@dataclass(frozen=True)
class Balancer:
    title: str
    name: str                       # in DESIGNS
    blocked: tuple[int, ...] = ()   # outputs, counted from 0
    # What comes in, from balancers.SUPPLIES. Not the same on every input and
    # not full: full belts go through a splitter as if it were not there (F77).
    supplies: tuple[str, ...] = balancers.UNEVEN

    @property
    def fed(self) -> list[str]:
        return list(self.supplies[:len(DESIGNS[self.name].inputs)])

    @property
    def size(self) -> tuple[int, int]:
        return self.text_x + TEXT_W, balancers.height_of(DESIGNS[self.name])

    @property
    def text_x(self) -> int:
        return balancers.width_of(DESIGNS[self.name]) + 1


FIELDS = [Field("Ore field 30 x 30: drills on both sides, lines merged", "merged", 28, 2),
          # A quarter of a belt each: 7 burner inserters take that.
          Field("Ore field 30 x 30: drills on one side", "one side", 7, 1)]
FULL = ("32 inserters",) * 4
BALANCERS = [
    Balancer("Lane balancer, only the left lane comes in", "lanes", supplies=("10 inserters, one lane",)),
    Balancer("2 to 2", "2 to 2"),
    Balancer("2 to 1", "2 to 1"),
    Balancer("1 to 2", "1 to 2"),
    Balancer("1 to 4", "1 to 4"),
    Balancer("1 to 4, output 2 blocked", "1 to 4", (1,)),
    Balancer("3 to 1 without a loop", "3 to 1 simple"),
    Balancer("3 to 1", "3 to 1"),
    Balancer("1 to 3", "1 to 3"),
    Balancer("1 to 3, output 2 blocked", "1 to 3", (1,)),
    Balancer("4 to 2, small", "4 to 2"),
    Balancer("2 to 4, small", "2 to 4"),
    Balancer("4 to 4, small", "4 to 4"),
    Balancer("4 to 2, large", "4 to 2 full"),
    Balancer("2 to 4, large", "2 to 4 full"),
    Balancer("2 to 3", "2 to 3"),
    Balancer("2 to 3, output 3 blocked", "2 to 3", (2,)),
    Balancer("Full belts: 2 to 3, no priority, 3 blocked", "2 to 3 loop", (2,), FULL),
    Balancer("Full belts: 2 to 3, priority, 3 blocked", "2 to 3", (2,), FULL),
    Balancer("3 to 2", "3 to 2"),
    Balancer("4 to 4, large", "4 to 4 full"),
    Balancer("4 to 4, large, output 4 blocked", "4 to 4 full", (3,)),
    Balancer("1 to 3 even, output 2 blocked", "1 to 3 even", (1,)),
    Balancer("3 to 1 even", "3 to 1 even"),
    Balancer("2 to 3 even, output 3 blocked", "2 to 3 even", (2,)),
    Balancer("3 to 2 even", "3 to 2 even"),
    Balancer("1 to 4 even, output 2 blocked", "1 to 4 even", (1,)),
    Balancer("2 to 4 even, output 4 blocked", "2 to 4 even", (3,)),
    Balancer("4 to 2 even", "4 to 2 even"),
    Balancer("4 to 4 even, output 4 blocked", "4 to 4 even", (3,)),
    Balancer("Full belts: 4 to 4 even, all open", "4 to 4 even", supplies=FULL),
]
PARTS: list[Field | Balancer] = [*FIELDS, *BALANCERS]


def places() -> list[tuple[int, int]]:
    """The top-left tile of every part, seen from (X0, Y0): the fields in the
    first row, the balancers in rows below them."""
    found, x, y = [], 0, 0
    for f in FIELDS:
        found.append((x, y))
        x += f.size[0] + GAP
    y += max(f.size[1] for f in FIELDS) + GAP
    x = deepest = 0
    for b in BALANCERS:
        width, height = b.size
        if x + width > WIDTH:
            x, y, deepest = 0, y + deepest + GAP, 0
        found.append((x, y))
        x, deepest = x + width, max(deepest, height)
    return found


def whole_size() -> tuple[int, int]:
    corners = [(x + part.size[0], y + part.size[1]) for (x, y), part in zip(places(), PARTS)]
    return max(x for x, _ in corners), max(y for _, y in corners)


def whole(rcon: Rcon) -> World:
    # as_is: connecting must not freeze what somebody is looking at.
    return World(rcon, X0, Y0, *whole_size(), as_is=True)


def _world_of(rcon: Rcon, i: int) -> World:
    x, y = places()[i]
    return World(rcon, X0 + x, Y0 + y, *PARTS[i].size, as_is=True)


def _write(w: World, x: int, y: int, lines: list[str]) -> None:
    for i, line in enumerate(lines):
        w.label(line, x, y + i)


def build_field(w: World, f: Field) -> Callable[[], int]:
    """Returns what counts the ore that is still in the ground."""
    p = f.plan()
    ore_field.build(w, p, ORE_PER_TILE, drained=False, endless=True)
    _write(w, ore_field.MARGIN, 0, [
        f.title,
        f"{len(p.drills())} burner drills, {len(p.ends)} belts, {f.inserters} inserters and chests per belt",
        f"{p.cost(w):.0f} raw material, {1 - len(p.reached()) / (p.width * p.height):.0%} of the ore stays behind",
        "Free: nuclear fuel for coal, ore that never ends, chests that empty themselves"])
    return lambda: ore_field.left_over(w)


def build_balancer(w: World, b: Balancer) -> World:
    """Returns the area with the belts behind the outputs."""
    design = DESIGNS[b.name]
    outputs = balancers.install(w, design, b.fed, b.blocked)
    width, height = design.size
    _write(w, b.text_x, 3, [b.title, f"{width} x {height} tiles, {design.cost(w):.0f} raw material",
                            "Burner inserters per input: " + ", ".join("0" if s == "empty" else s.split()[0] for s in b.fed),
                            "Free: nuclear fuel, chests that stay full, and what takes it away"])
    return World(w.rcon, w.x0 + 1, w.y0 + outputs[0][1], width, balancers.OUTLET - 1, as_is=True)


def outcome(b: Balancer, looks: list[dict]) -> Outcome:
    design = DESIGNS[b.name]
    flow = tuple((0.0,) * len(design.inputs) if i in b.blocked else
                 balancers.flow_of([e for e in looks if e["x"] == column], len(design.inputs))
                 for i, column in enumerate(design.outputs))
    return Outcome(flow, tuple(sum(balancers.SUPPLIES[s]) for s in b.fed),
                   tuple(0 if i in b.blocked else rig.FULL_BELT for i in range(len(design.outputs))),
                   (None,) * len(design.outputs))


def _numbers(amounts: list[float]) -> str:
    return " + ".join(f"{n:.0f}" for n in amounts)


def pass_live(w: World, ticks: int) -> None:
    """Waits until the game itself is `ticks` further, at the speed people see."""
    end = w.tick() + ticks
    while (left := end - w.tick()) > 0:
        time.sleep(min(5, max(0.01, left / 60)))


def _next_dig(w: World, count: Callable[[], int], let_pass: Callable[[World, int], None]) -> tuple[int, int]:
    """The tick at which ore leaves the ground, and what is left then. All drills
    started together and dig together, once every 4 seconds: counting from any
    other moment can be a whole dig wrong."""
    first = count()
    for _ in range(300):
        let_pass(w, 2)
        if (left := count()) != first:
            return w.tick(), left
    raise GameError("the drills stand still")


def build(rcon: Rcon, let_pass: Callable[[World, int], None] = pass_live) -> list[float | Outcome]:
    """Builds, measures and labels every part; returns ore per minute of the
    fields and the outcome of the balancers. `let_pass` lets the time go on."""
    all_of_it = whole(rcon)
    live = let_pass is pass_live
    try:
        all_of_it.reset()
        worlds = [_world_of(rcon, i) for i in range(len(PARTS))]
        ore_left = [build_field(w, f) for w, f in zip(worlds, FIELDS)]
        belts = [build_balancer(w, b) for w, b in zip(worlds[len(FIELDS):], BALANCERS)]
        rig.refuel(all_of_it)
        if live:
            all_of_it.resume()
            all_of_it.say(f"[AI] {len(PARTS)} parts built; the measured results follow in 6 minutes")
        let_pass(all_of_it, WARM_UP)
        before = [_next_dig(all_of_it, count, let_pass) for count in ore_left]
        looks: list[list[dict]] = [[] for _ in belts]
        for _ in range(LOOKS):
            for seen, belt in zip(looks, belts):
                seen += belt.state()
            let_pass(all_of_it, rig.LOOK_EVERY)
        after = [_next_dig(all_of_it, count, let_pass) for count in ore_left]
        mined = [(ore - ore_now) * rig.MINUTE / (now - then) for (then, ore), (now, ore_now) in zip(before, after)]
        results: list[float | Outcome] = [*mined, *(outcome(b, seen) for b, seen in zip(BALANCERS, looks))]
        for w, f, ore in zip(worlds, FIELDS, mined):
            _write(w, ore_field.MARGIN, 4, [f"Measured: {ore:.0f} ore per minute, {ore / rig.FULL_BELT:.1f} full belts"])
        for w, b, r in zip(worlds[len(FIELDS):], BALANCERS, results[len(FIELDS):]):
            _write(w, b.text_x, 7, ["Measured, per minute:", f"in {_numbers(r.taken)}", f"out {_numbers(r.given)}",
                                  f"{r.throughput:.0%} of what is possible", f"even: in {r.even_inputs:.0%}, out {r.even_outputs:.0%}"])
        return results
    finally:
        if live:
            all_of_it.resume()  # also when building failed halfway


def remove(rcon: Rcon) -> None:
    w = whole(rcon)
    try:
        w.reset()
    finally:
        w.resume()


def go(rcon: Rcon, number: int) -> int:
    part, w = PARTS[number - 1], _world_of(rcon, number - 1)
    w.say(f"[AI] {number}: {part.title}")
    # A balancer stands at the left of its cell, its text beside it.
    return w.spectate() if isinstance(part, Field) else w.spectate(12, w.area["h"] // 2)


def ticks_per_second(w: World, seconds: float = 10) -> float:
    start, tick = time.monotonic(), w.tick()
    time.sleep(seconds)
    return (w.tick() - tick) / (time.monotonic() - start)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--server", nargs=3, metavar=("NAME", "GAME_PORT", "RCON_PORT"), default=["watch", "34197", "27015"])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "list", "refuel", "keep", "speed", "remove"):
        commands.add_parser(name)
    commands.add_parser("go").add_argument("number", type=int, choices=range(1, len(PARTS) + 1), metavar=f"1-{len(PARTS)}")
    args = parser.parse_args()
    if args.command == "list":
        for i, part in enumerate(PARTS, 1):
            print(f"{i:>2}  {part.title}")
        return
    name, game_port, rcon_port = args.server
    rcon = Server(name, int(game_port), int(rcon_port)).connect()
    if args.command == "build":
        for i, (part, r) in enumerate(zip(PARTS, build(rcon)), 1):
            text = (f"in {_numbers(r.taken)}, out {_numbers(r.given)}, throughput {r.throughput:.0%}"
                    if isinstance(r, Outcome) else f"{r:.0f} ore per minute")
            print(f"{i:>2}  {part.title:<56} {text}")
        print(f"The game makes {ticks_per_second(whole(rcon)):.1f} ticks per second; 60 is normal")
    elif args.command == "go":
        print("spectators:", go(rcon, args.number))
    elif args.command == "refuel":
        print("machines refuelled:", rig.refuel(whole(rcon)))
    elif args.command == "keep":
        while True:
            print(time.strftime("%H:%M"), "machines refuelled:", rig.refuel(whole(rcon)), flush=True)
            time.sleep(3600)
    elif args.command == "speed":
        print(f"{ticks_per_second(whole(rcon)):.1f} ticks per second; 60 is normal")
    else:
        remove(rcon)
        print("removed")


if __name__ == "__main__":
    main()
