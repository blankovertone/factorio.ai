"""Meekijken: bouwt de basisketens op een server waar Koen kan inloggen.

    python -m game.kijk start    server starten en de ketens bouwen
    python -m game.kijk bouw     veld leegmaken en opnieuw bouwen
    python -m game.kijk toeschouwer   wie ingelogd is mag vrij rondkijken
    python -m game.kijk stop     server stoppen

Inloggen: Factorio 1.1.110 -> Multiplayer -> Connect to address -> localhost:34197
"""

from __future__ import annotations

import sys
import time

from game import ketens
from game.server import Server
from game.wereld import Erts, Wereld

SERVER = Server("kijk", 34197, 27015)
RIJEN = [
    (4, "1. drill -> kist", ketens.drill_kist),
    (12, "2. drill -> belt -> kist", ketens.drill_belt_kist),
    (20, "3. drill -> furnace -> kist", ketens.drill_furnace_kist),
]


def bouw(w: Wereld) -> list[tuple[str, tuple[int, int]]]:
    w.reset([Erts("iron-ore", 2, y - 1, 6, 4) for y, _, _ in RIJEN])
    kisten = [(naam, keten(w, 4, y)) for y, naam, keten in RIJEN]
    w.laat_lopen()
    return kisten


def main(args: list[str]) -> None:
    if args == ["stop"]:
        SERVER.stop()
        print("meekijkserver gestopt")
        return
    if args == ["toeschouwer"]:
        print("toeschouwers:", Wereld(SERVER.verbind()).maak_toeschouwers())
        return
    if args not in (["start"], ["bouw"]):
        sys.exit(__doc__)
    w = Wereld(SERVER.start() if args == ["start"] else SERVER.verbind())
    kisten = bouw(w)
    w.zeg("[AI] Drie ketens gebouwd, rechts van het startpunt")
    time.sleep(20)
    for naam, kist in kisten:
        print(f"{naam:<30} kist na 20 s: {w.op(*kist)['inhoud']}")
    print("Inloggen: localhost:34197")


if __name__ == "__main__":
    main(sys.argv[1:])
