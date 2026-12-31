"""Snelheid meten op een eigen server: python -m game.meet"""

from __future__ import annotations

import time

from game import ketens
from game.server import Server
from game.wereld import Erts, Wereld

IJZER = [Erts("iron-ore", 2, 3, 6, 4)]


def meet(naam: str, keer: int, werk) -> None:
    begin = time.perf_counter()
    for _ in range(keer):
        werk()
    print(f"{naam:<42} {(time.perf_counter() - begin) / keer * 1000:8.1f} ms")


def main() -> None:
    server = Server("meet", 34299, 27117)
    w = Wereld(server.start())
    try:
        def ronde(ticks: int) -> None:
            w.reset(IJZER)
            ketens.drill_furnace_kist(w, 4, 4)
            w.wacht(ticks)

        ronde(1)
        meet("toestand lezen", 200, w.toestand)
        meet("veld resetten", 50, lambda: w.reset(IJZER))
        meet("reset + keten bouwen, 1 tick", 50, lambda: ronde(1))
        meet("reset + keten bouwen, 3600 ticks (1 min)", 20, lambda: ronde(3600))
        meet("alleen 36000 ticks (10 min)", 5, lambda: w.wacht(36000))
    finally:
        server.stop()


if __name__ == "__main__":
    main()
