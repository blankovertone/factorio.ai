"""De eerste bouwstappen als script, zonder AI (todo 2.3 t/m 2.5).

Elke functie bouwt één keten met de drill linksboven op (x, y), op ijzererts,
en geeft terug waar de eindkist staat. Een keten is 2 tegels hoog of meer; hou
er 6 vrij.
"""

from __future__ import annotations

from game.wereld import OOST, Resultaat, SpelFout, Wereld

# Genoeg voor ruim 20 minuten. Een drill verbruikt 1 coal per 27 seconden, een
# inserter in deze ketens 1 per ruim 4 minuten (gemeten 2026-12-31).
COAL = 50
COAL_INSERTER = 10


def _moet(r: Resultaat, wat: str) -> Resultaat:
    if not r.ok:
        raise SpelFout(f"{wat}: {r.reden}")
    return r


def _drill(w: Wereld, x: int, y: int) -> tuple[int, int]:
    r = _moet(w.plaats("burner-mining-drill", x, y, OOST), "drill")
    _moet(w.vul(x, y, "coal", COAL), "coal in drill")
    return r.uitvoer


def drill_kist(w: Wereld, x: int, y: int) -> tuple[int, int]:
    kist = _drill(w, x, y)
    _moet(w.plaats("wooden-chest", *kist), "kist")
    return kist


def drill_belt_kist(w: Wereld, x: int, y: int, lengte: int = 4) -> tuple[int, int]:
    """Een belt levert niet zelf in een kist: daar moet een inserter tussen."""
    bx, by = _drill(w, x, y)
    for i in range(lengte):
        _moet(w.plaats("transport-belt", bx + i, by, OOST), "belt")
    return _inserter_naar_kist(w, bx + lengte, by)


def drill_furnace_kist(w: Wereld, x: int, y: int) -> tuple[int, int]:
    fx, fy = _drill(w, x, y)
    _moet(w.plaats("stone-furnace", fx, fy), "furnace")
    _moet(w.vul(fx, fy, "coal", COAL), "coal in furnace")
    return _inserter_naar_kist(w, fx + 2, fy)


def _inserter_naar_kist(w: Wereld, x: int, y: int) -> tuple[int, int]:
    r = _moet(w.plaats("burner-inserter", x, y, OOST), "inserter")
    _moet(w.vul(x, y, "coal", COAL_INSERTER), "coal in inserter")
    _moet(w.plaats("wooden-chest", *r.uitvoer), "kist")
    return r.uitvoer
