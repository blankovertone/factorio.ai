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


# Tegels van drill_furnace_kist ten opzichte van de drill: 6 breed, 2 hoog.
DRILL = [(dx, dy) for dx in (0, 1) for dy in (0, 1)]
REST = [(dx, dy) for dx in (2, 3) for dy in (0, 1)] + [(4, 0), (5, 0)]


def zoek_plek(grond: list[str], erts: list[str], soort: str = "i") -> tuple[int, int] | None:
    """Plek voor drill_furnace_kist, zo dicht mogelijk bij het midden van het
    veld: de drill volledig op erts, en alle tegels vrij."""
    h, b = len(grond), len(grond[0])
    plekken = [
        (x, y)
        for y in range(h - 1) for x in range(b - 5)
        if all(erts[y + dy][x + dx] == soort for dx, dy in DRILL)
        and all(grond[y + dy][x + dx] == "." for dx, dy in DRILL + REST)
    ]
    return min(plekken, key=lambda p: (p[0] - b // 2) ** 2 + (p[1] - h // 2) ** 2, default=None)


def bouw_op_kaart(w: Wereld) -> tuple[int, int]:
    """Zoekt zelf een plek op een echte kaart en bouwt daar de plaatketen."""
    plek = zoek_plek(*w.terrein())
    if plek is None:
        raise SpelFout("geen plek voor de keten op het ijzererts")
    return drill_furnace_kist(w, *plek)
