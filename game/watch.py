"""Watching: builds on a server that Koen can join.

    python -m game.watch start      start the server and build the basic chains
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
ROWS = [
    (4, "1. drill -> chest", chains.drill_chest),
    (12, "2. drill -> belt -> chest", chains.drill_belt_chest),
    (20, "3. drill -> furnace -> chest", chains.drill_furnace_chest),
]


def build_field(rcon: Rcon) -> None:
    w = World(rcon)
    w.reset([Ore("iron-ore", 2, y - 1, 6, 4) for y, _, _ in ROWS])
    chests = [(name, chain(w, 4, y)) for y, name, chain in ROWS]
    w.resume()
    w.say("[AI] Three chains built, to the right of the starting point")
    time.sleep(20)
    for name, chest in chests:
        print(f"{name:<30} chest after 20 s: {w.at(*chest)['contents']}")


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
    w = World.map(rcon, n, as_is=True) if n else World(rcon, as_is=True)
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
            print("spectators:", World(SERVER.connect(), as_is=True).spectate())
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
