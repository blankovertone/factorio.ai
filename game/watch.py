"""Watching: builds on a server that Koen can join.

    python -m game.watch start      start the server and build all chains side by side
    python -m game.watch build      clear the grass field and build again
    python -m game.watch spectate   players become free-moving spectators
    python -m game.watch maps       build the plate chain on ten real maps
    python -m game.watch go 3       take spectators to map 3 (0 = grass field)
    python -m game.watch tour       all maps, 20 seconds each
    python -m game.watch stop       stop the server

Join: Factorio 1.1.110 -> Multiplayer -> Connect to address -> localhost:34197
"""

from __future__ import annotations

import sys
import time

from game import chains
from game.rcon import Rcon
from game.server import Server
from game.world import Ore, World

SERVER = Server("watch", 34197, 27015)
MAPS = range(1, 11)
# The chains on the grass field, two next to each other: label, ore, product, shape.
CHAINS = [
    ("drill -> chest: iron ore", "iron-ore", "iron-ore", chains.layout()),
    ("drill -> furnace -> chest: iron plates", "iron-ore", "iron-plate", chains.layout(furnace=True)),
    *((f"drill -> belt -> chest: {name}", ore, ore, chains.layout(belt=4))
      for name, ore in [("iron ore", "iron-ore"), ("copper ore", "copper-ore"), ("coal", "coal"), ("stone", "stone")]),
    *((f"drill -> {belt} -> furnace -> chest: {metal} plates", f"{metal}-ore", f"{metal}-plate",
       chains.layout(belt=4, corner=belt != "belt", furnace=True))
      for belt in ("belt", "corner belt") for metal in ("iron", "copper")),
    ("drill -> furnace -> furnace -> chest: steel", "iron-ore", "steel-plate", chains.layout(furnace=2)),
    ("drill -> belt -> furnace -> furnace -> chest: steel", "iron-ore", "steel-plate", chains.layout(belt=4, furnace=2)),
    ("drill -> furnace -> chest: stone bricks", "stone", "stone-brick", chains.layout(furnace=1)),
    ("drill -> belt -> furnace -> chest: stone bricks", "stone", "stone-brick", chains.layout(belt=4, furnace=1)),
]
COLUMNS = 2
ROWS = -(-len(CHAINS) // COLUMNS)
# Room for the biggest chain (14 wide, or 7 high), its label and a path.
CELL_W, CELL_H = 28, 11


def field(rcon: Rcon, as_is: bool = False) -> World:
    return World(rcon, width=COLUMNS * CELL_W, height=ROWS * CELL_H, as_is=as_is)


def build_chains(w: World) -> list[tuple[str, str, tuple[int, int]]]:
    """Clears the field and builds everything: (label, product, chest) per chain."""
    drills = [(3 + CELL_W * (i % COLUMNS), 3 + CELL_H * (i // COLUMNS)) for i in range(len(CHAINS))]
    w.reset([Ore(ore, x - 1, y - 1, 3, 4) for (x, y), (_, ore, _, _) in zip(drills, CHAINS)])
    built = []
    for (x, y), (label, _, product, parts) in zip(drills, CHAINS):
        w.label(label, x - 1, y - 3)
        built.append((label, product, chains.build(w, x, y, parts)))
    return built


def build_field(rcon: Rcon) -> None:
    w = field(rcon)
    built = build_chains(w)
    w.resume()
    w.say(f"[AI] {len(built)} chains built, to the right of the starting point")
    time.sleep(20)
    for label, _, chest in built:
        print(f"{label:<56} chest after 20 s: {w.at(*chest)['contents']}")


def build_maps(rcon: Rcon) -> None:
    built = []
    for n in MAPS:
        w = World.map(rcon, n)
        built.append((n, w, chains.build_on_map(w)))
    w.resume()
    time.sleep(30)
    for n, w, chest in built:
        print(f"map {n:>2}: chest after 30 s: {w.at(*chest)['contents']}")


def go(rcon: Rcon, n: int) -> None:
    w = World.map(rcon, n, as_is=True) if n else field(rcon, as_is=True)
    chest = next((e for e in w.state() if e["name"] == "wooden-chest"), None)
    w.spectate(*((chest["x"], chest["y"]) if chest else ()))
    w.say(f"[AI] Map {n}" if n else "[AI] Grass field")


def tour(rcon: Rcon) -> None:
    for n in MAPS:
        go(rcon, n)
        time.sleep(20)


def main(args: list[str]) -> None:
    match args:
        case ["start"]:
            build_field(SERVER.start())
            print("Join: localhost:34197")
        case ["build"]:
            build_field(SERVER.connect())
        case ["spectate"]:
            print("spectators:", field(SERVER.connect(), as_is=True).spectate())
        case ["maps"]:
            build_maps(SERVER.connect())
        case ["go", n] if n.isdecimal() and int(n) <= len(MAPS):
            go(SERVER.connect(), int(n))
        case ["tour"]:
            tour(SERVER.connect())
        case ["stop"]:
            SERVER.stop()
            print("watch server stopped")
        case _:
            sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
