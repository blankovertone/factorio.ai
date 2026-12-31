"""
architect.logistics -- welke belt en welke inserter haalt deze rate?

Twee vragen die bij elk blok terugkomen zodra het aantal machines vaststaat:
kan de belt de stroom aan, en kan één inserter een machinepoort bijhouden.

Alle doorvoercijfers zijn afgeleid uit de prototypedata, niet overgetypt:

    belt      items/s = speed (tegels/tick) * 60 * 4 items/tegel * 2 lanes
    inserter  items/s = rotation_speed * 60 swings/s * handgrootte

De handgrootte komt uit research: `inserter-stack-size-bonus` brengt de
gewone inserters op 3, `stack-inserter-capacity-bonus` de stack inserter op
12. Anders dan mining productivity hebben die reeksen wél een eindpunt, dus
"alles onderzocht" is hier welgedefinieerd.

VOORBEHOUD -- dit zijn bovengrenzen. De echte doorvoer van een inserter
hangt af van de afstand, of hij van een belt of uit een machine pakt, en of
zijn hand vol raakt voor hij draait. Chest-to-chest haalt hij deze waarde;
machine-to-belt niet altijd. Wat hier staat is dus een zeef die te trage
opties uitsluit, geen belofte. Meten in de sim blijft nodig.
"""

from __future__ import annotations

from dataclasses import dataclass

from architect.tree import RecipeBook

# Kleuren zoals spelers ze noemen -- dat is hoe de vraag gesteld wordt
# ("geel, rood of blauw?"), terwijl de data de interne namen gebruikt.
BELT_KLEUR = {
    "transport-belt": "geel",
    "fast-transport-belt": "rood",
    "express-transport-belt": "blauw",
}
INSERTER_KLEUR = {
    "burner-inserter": "burner",
    "inserter": "geel",
    "long-handed-inserter": "rood",
    "fast-inserter": "blauw",
    "filter-inserter": "blauw (filter)",
    "stack-inserter": "groen",
    "stack-filter-inserter": "groen (filter)",
}
# Volgorde van goedkoop naar duur; de eerste die de rate haalt wint.
BELT_VOLGORDE = ["transport-belt", "fast-transport-belt", "express-transport-belt"]
INSERTER_VOLGORDE = ["inserter", "long-handed-inserter", "fast-inserter",
                     "stack-inserter"]


@dataclass(frozen=True)
class Doorvoer:
    naam: str
    kleur: str
    per_s: float
    aantal: int = 1

    @property
    def totaal(self) -> float:
        return self.per_s * self.aantal

    def __str__(self) -> str:
        stuks = f"{self.aantal}x " if self.aantal > 1 else ""
        return f"{stuks}{self.kleur} ({self.totaal:.1f}/s)"


def belt_doorvoer(book: RecipeBook, naam: str) -> float:
    return book.logistics.get(naam, {}).get("items_per_s", 0.0)


def inserter_doorvoer(book: RecipeBook, naam: str) -> float:
    """Swings per seconde maal de handgrootte na volledig onderzoek."""
    spec = book.logistics.get(naam, {})
    swings = spec.get("swings_per_s", 0.0)
    research = book.logistics.get("_research", {})
    hand = (research.get("stack_inserter_hand", 12) if naam.startswith("stack")
            else research.get("inserter_hand", 3))
    return swings * hand


def kies_belt(book: RecipeBook, rate: float) -> Doorvoer:
    """Goedkoopste belt-tier die de rate haalt; anders meerdere lijnen blauw."""
    for naam in BELT_VOLGORDE:
        per_s = belt_doorvoer(book, naam)
        if per_s >= rate - 1e-9:
            return Doorvoer(naam, BELT_KLEUR[naam], per_s)
    naam = BELT_VOLGORDE[-1]
    per_s = belt_doorvoer(book, naam)
    import math
    return Doorvoer(naam, BELT_KLEUR[naam], per_s, math.ceil(rate / per_s - 1e-9))


def kies_inserter(book: RecipeBook, rate: float, *, max_stuks: int = 3,
                  afstand: int = 1) -> Doorvoer:
    """Goedkoopste inserter die de rate haalt, desnoods een paar naast elkaar.

    `afstand` is niet vrijblijvend: de long-handed inserter pakt op twee
    tegels en kan dus juist NIET tussen twee aangrenzende machines staan,
    terwijl de andere drie precies dat wel doen en niet verder reiken. De
    afstand bepaalt dus welke tiers überhaupt kandidaat zijn -- dat is een
    plaatsingsregel die in de doorvoerkeuze thuishoort, niet erbuiten.

    Twee blauwe naast elkaar is vaak goedkoper dan één groene: een stack
    inserter kost advanced circuits, een fast inserter niet.
    """
    import math
    toegestaan = ([n for n in INSERTER_VOLGORDE if n != "long-handed-inserter"]
                  if afstand == 1 else ["long-handed-inserter"])
    kandidaten = []
    for naam in toegestaan:
        per_s = inserter_doorvoer(book, naam)
        if per_s <= 0:
            continue
        stuks = math.ceil(rate / per_s - 1e-9)
        if stuks <= max_stuks:
            kandidaten.append(Doorvoer(naam, INSERTER_KLEUR[naam], per_s, stuks))
    if not kandidaten:
        naam = toegestaan[-1]
        per_s = inserter_doorvoer(book, naam)
        return Doorvoer(naam, INSERTER_KLEUR[naam], per_s,
                        math.ceil(rate / per_s - 1e-9))
    # minste inserters wint; bij gelijkspel de goedkoopste tier
    return min(kandidaten, key=lambda d: (d.aantal, INSERTER_VOLGORDE.index(d.naam)))
