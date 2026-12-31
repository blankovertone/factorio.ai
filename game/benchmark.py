"""Measure speed on a separate server: python -m game.benchmark"""

from __future__ import annotations

import time
from collections.abc import Callable

from game import chains
from game.server import Server
from game.world import Ore, World

IRON = [Ore("iron-ore", 2, 3, 6, 4)]


def measure(name: str, times: int, work: Callable[[], object]) -> None:
    start = time.perf_counter()
    for _ in range(times):
        work()
    print(f"{name:<42} {(time.perf_counter() - start) / times * 1000:8.1f} ms")


def main() -> None:
    server = Server("benchmark", 34299, 27117)
    w = World(server.start())
    try:
        def episode(ticks: int) -> None:
            w.reset(IRON)
            chains.drill_furnace_chest(w, 4, 4)
            w.run(ticks)

        episode(1)
        measure("read state", 200, w.state)
        measure("reset area", 50, lambda: w.reset(IRON))
        measure("reset + build chain, 1 tick", 50, lambda: episode(1))
        measure("reset + build chain, 3600 ticks (1 min)", 20, lambda: episode(3600))
        measure("36000 ticks only (10 min)", 5, lambda: w.run(36000))
    finally:
        server.stop()


if __name__ == "__main__":
    main()
