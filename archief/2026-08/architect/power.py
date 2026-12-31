"""
architect.power -- van megawatt naar aantallen.

Een stroomvraag is geen stroomvoorziening: een reactor levert wármte, en
pas een heat exchanger plus een steam turbine maakt daar elektriciteit van.
De omrekening loopt dus over drie stappen, en de bottleneck is de turbine,
niet de reactor.

Alle constanten komen uit de prototypedata; waar dat niet kan staat het er
met zoveel woorden bij (zie DAGDEEL).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from architect.tree import RecipeBook, _kw

# Steam turbine: `fluid_usage_per_tick` steam per tick, opgestookt van
# default_temperature naar maximum_temperature, maal de heat_capacity van
# steam. Al die vier velden staan in de prototypes, dus dit getal is
# afgeleid en niet overgetypt.
def turbine_mw(book: RecipeBook, *, ticks_per_second: int = 60) -> float:
    steam = book.items.get("steam", {})
    per_tick = steam.get("turbine_usage", 1.0)
    dt = steam.get("max_temperature", 500) - steam.get("default_temperature", 15)
    kj_per_eenheid = steam.get("heat_capacity_kj", 0.2)
    return per_tick * ticks_per_second * dt * kj_per_eenheid / 1000.0


# Zonnepanelen leveren alleen overdag. De verhouding tussen piekvermogen en
# etmaalgemiddelde volgt uit de daglengte-instellingen van de kaart en staat
# NIET in de prototypes -- 0,70 is de bekende waarde voor de standaardkaart
# (wiki). Vandaar een parameter en geen constante in een formule.
DAGDEEL = 0.70
ACCU_PER_PANEEL = 0.84          # zelfde bron, zelfde voorbehoud


@dataclass(frozen=True)
class NuclearPlan:
    mw: float
    reactors: int
    reactor_blok: tuple[int, int]
    heat_exchangers: int
    turbines: int
    geleverd_mw: float

    def __str__(self) -> str:
        h, w = self.reactor_blok
        return (f"{self.mw:.0f} MW: {self.reactors} reactoren ({h}x{w}-blok, "
                f"{self.geleverd_mw:.0f} MW warmte), "
                f"{self.heat_exchangers} heat exchangers, "
                f"{self.turbines} steam turbines")


def _blok_mw(h: int, w: int, per_reactor: float, bonus: float) -> float:
    """Vermogen van een aaneengesloten reactorblok.

    Elke reactor krijgt `neighbour_bonus` per aangrenzende reactor, dus een
    2x2 levert 480 MW en niet 160. Dat is precies waarom je er zo weinig
    nodig hebt als het lijkt.
    """
    paren = h * (w - 1) + w * (h - 1)          # aangrenzende reactorparen
    return h * w * per_reactor + 2 * paren * per_reactor * bonus


def nuclear_plan(book: RecipeBook, mw: float) -> NuclearPlan:
    """Kleinste 2xN-reactorblok dat de vraag dekt, plus de omzetting."""
    reactor = book.machines.get("nuclear-reactor")
    per_reactor = reactor.kw / 1000 if reactor else 40.0
    bonus = 1.0
    exchanger_mw = 10.0                         # energy_consumption van de exchanger
    per_turbine = turbine_mw(book)

    h, w = 2, 1
    while _blok_mw(h, w, per_reactor, bonus) < mw:
        w += 1
        if w > 64:
            break
    return NuclearPlan(
        mw=mw, reactors=h * w, reactor_blok=(h, w),
        heat_exchangers=math.ceil(mw / exchanger_mw - 1e-9),
        turbines=math.ceil(mw / per_turbine - 1e-9),
        geleverd_mw=_blok_mw(h, w, per_reactor, bonus),
    )


@dataclass(frozen=True)
class SolarPlan:
    mw: float
    panels: int
    accumulators: int
    tegels: int

    def __str__(self) -> str:
        return (f"{self.mw:.0f} MW: {self.panels:,} solar panels + "
                f"{self.accumulators:,} accumulators "
                f"({self.tegels / 1000:.0f}k tegels)")


def solar_plan(book: RecipeBook, mw: float, dagdeel: float = DAGDEEL) -> SolarPlan:
    """Panelen voor het etmaalgemiddelde, plus accu's voor de nacht."""
    paneel = book.machines.get("solar-panel")
    piek_kw = paneel.kw if paneel else 60.0
    per_paneel_mw = piek_kw * dagdeel / 1000
    panels = math.ceil(mw / per_paneel_mw - 1e-9)
    accus = math.ceil(panels * ACCU_PER_PANEEL - 1e-9)
    return SolarPlan(mw, panels, accus, panels * 9 + accus * 4)
