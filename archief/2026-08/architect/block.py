"""
architect.block -- van een recept naar een blokplan, voor elk recept.

Wat de green-circuit-oefening opleverde was niet een layout maar drie regels
die niets met green circuits te maken hebben. Die staan hier, en ze draaien
op elk recept in het boek:

  1. EXPANSIE      Maak een ingredient lokaal als het meer volume heeft dan
                   waar het uit komt. Een koperplaat wordt twee cable, dus
                   cable vervoeren kost dubbel zoveel belt als plaat
                   vervoeren. Op het hele raketpad geldt dat voor precies
                   twee recepten: copper-cable en plastic-bar.

  2. KOPPELRATIO   Zit een sub-recept in het blok, dan volgt het aantal
                   machines uit de recepten zelf en niet uit een layout-keuze.
                   Voor cable in circuits is dat 3 : 2 -- drie cable-
                   assemblers voeden er twee. Bij gelijke tiers valt de
                   crafting speed aan beide kanten weg.

  3. LANES         Een belt heeft twee lanes en die zijn los bruikbaar. Het
                   aantal beltlijnen is dus niet het aantal stromen maar de
                   helft, zolang elke stroom op een halve belt past.

Wat NIET generaliseert is de plattegrond zelf: fluids gaan door pipes en niet
over belts, en negen van de negentien bloktypes op het raketpad raken fluids.
Die krijgen hier een plan met poorten en machines, maar hun geometrie is een
ander probleem.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from architect import logistics as log
from architect.tree import Machine, Recipe, RecipeBook

# Marge op een aanvoerlijn. Een belt is geen vat waar iedereen gelijk uit
# tapt maar een stroom die langs de machines loopt: wie vooraan staat grijpt
# eerst. Precies genoeg aanvoeren werkt alleen in evenwicht en nooit tijdens
# het opstarten, dus een aanvoerlijn draagt meer dan het blok afneemt en het
# overschot loopt door. Dit getal is een ONTWERPKEUZE, geen meting -- de
# juiste waarde komt uit de simulator.
OVERVOER = 1.0


@dataclass(frozen=True)
class Port:
    """Wat er in of uit het blok gaat. Het contract met de buitenwereld."""
    item: str
    rate: float                       # items/s
    fluid: bool
    richting: str                     # "in" of "uit"


@dataclass
class BlockPlan:
    product: str
    rate: float                       # items/s van het hoofdproduct
    main: str                         # recept-naam
    internal: dict[str, str] = field(default_factory=dict)   # item -> recept
    machines: dict[str, int] = field(default_factory=dict)   # recept -> stuks
    machine_type: dict[str, str] = field(default_factory=dict)
    ports: list[Port] = field(default_factory=list)
    ratios: dict[str, str] = field(default_factory=dict)
    lijnen: list[str] = field(default_factory=list)
    pipes: list[str] = field(default_factory=list)
    inserters: dict[str, int] = field(default_factory=dict)
    tegels: int = 0
    kw: float = 0.0

    @property
    def n_machines(self) -> int:
        return sum(self.machines.values())

    @property
    def inputs(self) -> list[Port]:
        return [p for p in self.ports if p.richting == "in"]

    @property
    def outputs(self) -> list[Port]:
        return [p for p in self.ports if p.richting == "uit"]


def expansion(book: RecipeBook, recipe: Recipe) -> float:
    """Volume eruit gedeeld door volume erin, fluids niet meegeteld.

    Boven 1 betekent: transporteren van het product kost meer belt dan
    transporteren van zijn ingredienten, dus hoort het bij de afnemer.
    Fluids tellen niet mee omdat ze door een pipe gaan en daar is volume
    geen schaars goed op dezelfde manier.
    """
    vin = sum(v for k, v in recipe.inputs.items() if not book.is_fluid(k))
    vuit = sum(v for k, v in recipe.outputs.items() if not book.is_fluid(k))
    return vuit / vin if vin > 0 else float("inf")


def internalise(book: RecipeBook, recipe: Recipe,
                routes: dict[str, str] | None = None) -> dict[str, str]:
    """Welke ingredienten horen binnen dit blok gemaakt te worden?

    Alleen een directe stap: we halen cable naar binnen, niet de koperplaat
    daarachter. Dieper doorgaan maakt van elk blok de hele fabriek.

    Een recept zonder enige vaste invoer (solid fuel uit light oil, sulfur uit
    petroleum) krijgt expansie oneindig, en terecht: het maakt vaste stof uit
    iets dat toch al door een pipe komt. Die hoort per definitie bij de
    afnemer -- anders leg je een belt voor iets wat je gratis had kunnen
    aftakken.
    """
    routes = routes or {}
    uit: dict[str, str] = {}
    for item in recipe.inputs:
        if book.is_fluid(item) or item in book.raw_items:
            continue
        kandidaten = book.producers.get(item, [])
        naam = routes.get(item) or (kandidaten[0] if len(kandidaten) == 1 else None)
        if naam and expansion(book, book.recipes[naam]) > 1.0:
            uit[item] = naam
    return uit


def koppelratio(book: RecipeBook, hoofd: Recipe, sub: Recipe, item: str,
                m_hoofd: Machine, m_sub: Machine) -> float:
    """Hoeveel sub-machines per hoofdmachine.

    Bij gelijke tiers en gelijke recepttijd is dit puur
    `hoofd.inputs[item] / sub.outputs[item]` -- de crafting speed valt weg.
    """
    per_hoofd = m_hoofd.crafts_per_second(hoofd) * hoofd.inputs[item]
    per_sub = m_sub.crafts_per_second(sub) * sub.outputs[item]
    return per_hoofd / per_sub


def _breuk(x: float) -> str:
    """1.5 -> '3 : 2', 0.1667 -> '1 : 6'. Sub-machines tegenover hoofdmachines."""
    if x <= 0:
        return "-"
    for noemer in range(1, 13):
        teller = x * noemer
        if abs(teller - round(teller)) < 1e-6 and round(teller) > 0:
            return f"{round(teller)} : {noemer}"
    for teller in range(1, 13):
        noemer = teller / x
        if abs(noemer - round(noemer)) < 1e-6 and round(noemer) > 0:
            return f"{teller} : {round(noemer)}"
    return f"{x:.2f} : 1"


def plan(book: RecipeBook, product: str, rate: float,
         tier: dict[str, str] | None = None,
         routes: dict[str, str] | None = None) -> BlockPlan:
    """Plan het blok dat `rate` items/s van `product` levert.

    Werkt op elk recept in het boek; wat er uitkomt is het poortcontract plus
    de machine-aantallen, niet de plattegrond.
    """
    from architect.tree import TIER_EINDSPEL
    tier = tier or TIER_EINDSPEL
    routes = routes or {}

    kandidaten = book.producers.get(product, [])
    naam = routes.get(product) or (kandidaten[0] if kandidaten else None)
    if naam is None:
        raise ValueError(f"niets maakt {product!r}")
    hoofd = book.recipes[naam]
    m_hoofd = book.machines[tier[hoofd.category]]

    p = BlockPlan(product=product, rate=rate, main=naam)
    crafts = rate / hoofd.outputs[product]
    p.machines[naam] = math.ceil(crafts / m_hoofd.crafts_per_second(hoofd) - 1e-9)
    p.machine_type[naam] = m_hoofd.name

    # --- regel 1: welke ingredienten horen binnen ------------------------
    p.internal = internalise(book, hoofd, routes)

    # wat er per seconde het blok in moet, na internalisering
    behoefte: dict[str, float] = {}
    for item, per_craft in hoofd.inputs.items():
        behoefte[item] = behoefte.get(item, 0.0) + crafts * per_craft

    for item, sub_naam in p.internal.items():
        sub = book.recipes[sub_naam]
        m_sub = book.machines[tier[sub.category]]
        sub_crafts = behoefte.pop(item) / sub.outputs[item]
        p.machines[sub_naam] = math.ceil(
            sub_crafts / m_sub.crafts_per_second(sub) - 1e-9)
        p.machine_type[sub_naam] = m_sub.name
        # --- regel 2: de koppelverhouding
        p.ratios[sub_naam] = _breuk(
            koppelratio(book, hoofd, sub, item, m_hoofd, m_sub))
        for i2, per_craft in sub.inputs.items():
            behoefte[i2] = behoefte.get(i2, 0.0) + sub_crafts * per_craft

    # --- poorten ---------------------------------------------------------
    for item, per_s in sorted(behoefte.items()):
        p.ports.append(Port(item, per_s, book.is_fluid(item), "in"))
    for item, per_craft in sorted(hoofd.outputs.items()):
        p.ports.append(Port(item, crafts * per_craft, book.is_fluid(item), "uit"))

    # --- regel 3: lanes --------------------------------------------------
    vast = [p2 for p2 in p.ports if not p2.fluid]
    p.pipes = [f"{p2.item} ({p2.rate:.3g}/s)" for p2 in p.ports if p2.fluid]
    rest = sorted(vast, key=lambda q: -q.rate)
    while rest:
        eerste = rest.pop(0)
        keuze = log.kies_belt(book, eerste.rate * 2 * OVERVOER)   # halve belt
        partner = next((q for q in rest
                        if q.rate * 2 * OVERVOER <= log.belt_doorvoer(book, keuze.naam)),
                       None)
        if partner is not None:
            rest.remove(partner)
            p.lijnen.append(f"{keuze.kleur}: {eerste.item} + {partner.item}")
        else:
            p.lijnen.append(f"{keuze.kleur}: {eerste.item}")

    # --- inserters en omvang ---------------------------------------------
    for recept_naam, aantal in p.machines.items():
        r = book.recipes[recept_naam]
        m = book.machines[p.machine_type[recept_naam]]
        poorten = len([i for i in r.inputs if not book.is_fluid(i)]) + \
                  len([o for o in r.outputs if not book.is_fluid(o)])
        per_machine = m.crafts_per_second(r)
        keuze = log.kies_inserter(book, per_machine * 3)
        p.inserters[keuze.naam] = p.inserters.get(keuze.naam, 0) + aantal * poorten
        p.tegels += aantal * m.size[0] * m.size[1]
        p.kw += aantal * m.kw
    return p
