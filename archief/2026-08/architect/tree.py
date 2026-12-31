"""
architect.tree -- de receptengraaf en de rate-solver.

Dit is laag 1 uit docs/architect/ARCHITECT.md: puur rekenen op data, geen geometrie.
Invoer is een doel ("0,333 rocket-part/s"), uitvoer is hoe vaak elk recept
per seconde moet draaien, hoeveel machines dat kost en hoeveel erts erin gaat.

Twee soorten vraag, en het verschil is wezenlijk:

  FLOW      een doorstroming in items/s -- hier komen machine-aantallen uit
  VOORRAAD  een eenmalige hoeveelheid (de silo bouwen) -- hier komt een
            materiaallijst uit, geen machines

Waarom een lineair stelsel en geen recursieve boomwandeling: recepten met
meerdere producten (advanced-oil-processing levert heavy, light en petroleum
tegelijk) maken van de graaf geen boom. Een bijproduct dat niemand afneemt
loopt vol en blokkeert zijn producent, dus de balans moet netto nul zijn --
dat is een vergelijking, geen optelsom. Zie docs/architect/ARCHITECT.md.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

STANDAARD_PAD = Path(__file__).resolve().parent.parent / "data" / "recipes-1.1.json"


# --------------------------------------------------------------- de graafdata
@dataclass(frozen=True)
class Recipe:
    name: str
    category: str
    energy: float                      # seconden bij crafting speed 1
    inputs: dict[str, float]
    outputs: dict[str, float]

    def net(self, item: str) -> float:
        """Netto opbrengst van dit item per craft; negatief als het verbruikt wordt."""
        return self.outputs.get(item, 0.0) - self.inputs.get(item, 0.0)


@dataclass(frozen=True)
class Machine:
    name: str
    type: str
    cats: tuple[str, ...]
    speed: float                       # crafting_speed, of mining_speed bij een drill
    size: tuple[int, int]
    kw: float

    def crafts_per_second(self, recipe: Recipe) -> float:
        return self.speed / recipe.energy


@dataclass
class RecipeBook:
    version: str
    items: dict[str, dict]
    resources: dict[str, dict]
    recipes: dict[str, Recipe]
    machines: dict[str, Machine]
    logistics: dict[str, dict] = field(default_factory=dict)
    producers: dict[str, list[str]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for naam, r in self.recipes.items():
            for item in r.outputs:
                self.producers.setdefault(item, []).append(naam)

    @property
    def raw_items(self) -> set[str]:
        """Wat de wereld gratis levert: erts, olie, water."""
        return {i for r in self.resources.values() for i in r.get("out", {})}

    def is_fluid(self, item: str) -> bool:
        return self.items.get(item, {}).get("type") == "fluid"


def _kw(tekst: str | None) -> float:
    """'375kW' / '1.5MW' -> kilowatt. Ontbreekt het veld, dan 0."""
    if not isinstance(tekst, str):
        return 0.0
    getal = "".join(c for c in tekst if c.isdigit() or c == ".")
    if not getal:
        return 0.0
    factor = 1000.0 if "MW" in tekst.upper().replace("KW", "") else 1.0
    return float(getal) * factor


def load(pad: Path | str = STANDAARD_PAD) -> RecipeBook:
    """Lees data/recipes-1.1.json. Bouwen met scripts/architect/build_recipes.py."""
    pad = Path(pad)
    if not pad.exists():
        raise FileNotFoundError(
            f"{pad} ontbreekt -- draai eerst: python scripts/architect/build_recipes.py")
    d = json.loads(pad.read_text(encoding="utf-8"))
    recipes = {
        n: Recipe(n, r["category"], float(r["energy"]), dict(r["in"]), dict(r["out"]))
        for n, r in d["recipes"].items()
    }
    machines = {}
    for n, m in d["machines"].items():
        snelheid = m.get("speed", m.get("mining_speed", 0.0))
        machines[n] = Machine(
            name=n, type=m["type"], cats=tuple(m.get("cats", ())),
            speed=float(snelheid), size=tuple(m.get("size", (1, 1))),
            kw=_kw(m.get("energy_usage")),
        )
    return RecipeBook(d["version"], d["items"], d["resources"], recipes, machines,
                      d.get("logistics", {}))


# ------------------------------------------------------------------- de solver
@dataclass
class Solution:
    book: RecipeBook
    demand: dict[str, float]           # wat er de fabriek uit moet, items/s
    rates: dict[str, float]            # recept -> crafts/s
    flows: dict[str, float]            # item -> netto items/s (grondstof = negatief)

    @property
    def raw(self) -> dict[str, float]:
        """Grondstofverbruik in items/s -- wat er de fabriek in moet."""
        return {i: -v for i, v in sorted(self.flows.items())
                if i in self.book.raw_items and v < -1e-9}


def close(book: RecipeBook, targets, routes: dict[str, str]) -> list[str]:
    """Welke recepten liggen tussen de doelen en de grondstoffen?

    `routes` kiest de producent voor elk item dat er meer dan een heeft. Een
    item zonder route en met meerdere producenten is een fout, geen gok --
    stil de eerste pakken verstopt precies de keuze die ertoe doet.
    """
    gekozen: list[str] = []
    gezien: set[str] = set()
    todo = list(targets)
    while todo:
        item = todo.pop()
        if item in gezien or item in book.raw_items:
            continue
        gezien.add(item)
        kandidaten = book.producers.get(item, [])
        if not kandidaten:
            continue                                   # blad: niet te maken
        if item in routes:
            naam = routes[item]
            if naam not in kandidaten:
                raise ValueError(f"route {naam!r} maakt geen {item!r}")
        elif len(kandidaten) > 1:
            raise ValueError(
                f"{item!r} heeft {len(kandidaten)} producenten {kandidaten} "
                f"-- kies er een via routes=")
        else:
            naam = kandidaten[0]
        if naam not in gekozen:
            gekozen.append(naam)
            todo += list(book.recipes[naam].inputs)
    return gekozen


def solve(book: RecipeBook, demand: dict[str, float],
          routes: dict[str, str] | None = None,
          surplus: set[str] | str | None = None) -> Solution:
    """Los op hoe vaak elk recept per seconde moet draaien.

    Per item i geldt  sum_r net(r, i) * x_r = vraag_i, met vraag_i de externe
    vraag (0 voor alles wat alleen intern rondgaat). Grondstoffen krijgen geen
    vergelijking: die komen van buiten en mogen dus negatief zijn.

    `surplus` haalt items uit de balans: ze mogen overblijven. Dat is géén
    gratis uitweg -- een fluid dat overblijft loopt in het echte spel vol en
    blokkeert zijn producent. Gebruik het alleen om een deelketen los te
    bekijken, of als er echt een afvoer is (flare, opslag). `"auto"` neemt
    precies de items die binnen deze recept-set geen enkele afnemer hebben.
    """
    routes = routes or {}
    namen = close(book, demand, routes)
    recepten = [book.recipes[n] for n in namen]

    alles = {i for r in recepten for i in (*r.inputs, *r.outputs)}
    if surplus == "auto":
        afnemers = {i for r in recepten for i in r.inputs}
        surplus = {i for i in alles if i not in afnemers and i not in demand}

    # te balanceren items: alles wat in de gekozen recepten voorkomt en geen
    # grondstof is. Een bijproduct krijgt zo vanzelf de eis "netto nul".
    items = sorted(alles - book.raw_items - (surplus or set()))

    A = np.array([[r.net(i) for r in recepten] for i in items], dtype=np.float64)
    d = np.array([demand.get(i, 0.0) for i in items], dtype=np.float64)

    if A.shape[0] != A.shape[1]:
        raise ValueError(
            f"stelsel is {A.shape[0]}x{A.shape[1]} en niet vierkant: "
            f"{A.shape[1]} recepten voor {A.shape[0]} items. "
            f"Een route te veel of te weinig gekozen.")
    x = np.linalg.solve(A, d)

    negatief = {n: v for n, v in zip(namen, x) if v < -1e-9}
    if negatief:
        raise ValueError(
            f"negatieve rate voor {negatief} -- deze routecombinatie kan de "
            f"vraag niet halen zonder een bijproduct te laten ophopen")

    rates = {n: float(v) for n, v in zip(namen, x)}
    flows: dict[str, float] = {}
    for r, v in zip(recepten, x):
        for item, aantal in r.outputs.items():
            flows[item] = flows.get(item, 0.0) + aantal * v
        for item, aantal in r.inputs.items():
            flows[item] = flows.get(item, 0.0) - aantal * v
    return Solution(book, dict(demand), rates, flows)


# ------------------------------------------------------------------- machines
# Welke machine draait welke categorie. Dit is de tier-keuze en verder niets:
# hij verandert de aantallen, nooit de structuur van de oplossing.
TIER_EINDSPEL = {
    "crafting": "assembling-machine-3",
    "basic-crafting": "assembling-machine-3",
    "advanced-crafting": "assembling-machine-3",
    "crafting-with-fluid": "assembling-machine-3",
    "smelting": "electric-furnace",
    "chemistry": "chemical-plant",
    "oil-processing": "oil-refinery",
    "rocket-building": "rocket-silo",
    "centrifuging": "centrifuge",
}
TIER_START = {**TIER_EINDSPEL,
              "crafting": "assembling-machine-1",
              "basic-crafting": "assembling-machine-1",
              "advanced-crafting": "assembling-machine-1",
              "crafting-with-fluid": "assembling-machine-2",  # AM1 kan geen fluid
              "smelting": "stone-furnace"}

DRILL = "electric-mining-drill"
PUMPJACK = "pumpjack"


@dataclass(frozen=True)
class MachineNeed:
    recipe: str
    machine: str
    exact: float                       # het onafgeronde aantal
    count: int                         # wat je werkelijk moet neerzetten
    kw: float

    @property
    def utilisatie(self) -> float:
        return self.exact / self.count if self.count else 0.0


def machines_needed(sol: Solution, tier: dict[str, str] = TIER_EINDSPEL
                    ) -> list[MachineNeed]:
    """Hoeveel machines per recept. Naar boven afgerond -- een halve assembler
    bestaat niet, en de rest-capaciteit is de buffer die je toch nodig hebt."""
    uit = []
    for naam, rate in sorted(sol.rates.items(), key=lambda kv: -kv[1]):
        r = sol.book.recipes[naam]
        m = sol.book.machines[tier[r.category]]
        exact = rate / m.crafts_per_second(r)
        aantal = math.ceil(exact - 1e-9)
        uit.append(MachineNeed(naam, m.name, exact, aantal, aantal * m.kw))
    return uit


def miners_needed(sol: Solution, mining_productivity: float = 0.0
                  ) -> list[MachineNeed]:
    """Drills en pumpjacks voor de grondstoffen. Water gaat via offshore pumps.

    `mining_productivity` is de enige research in 1.1 die productie raakt:
    +10 % per level, oneindig doorlopend, en hij geldt alleen voor drills --
    niet voor assemblers, furnaces of chemical plants. Geverifieerd in
    technology.lua: de modifier-types daar zijn militair, robot-, inserter-
    of labgerelateerd, plus deze ene. Zie docs/architect/ARCHITECT.md.
    """
    uit = []
    for item, per_sec in sol.raw.items():
        res = sol.book.resources.get(item, {})
        if res.get("category") == "offshore":
            per_machine, naam = res.get("rate", 1200.0), res.get("machine", "offshore-pump")
            kw = 0.0
        elif res.get("category") == "basic-fluid":
            m = sol.book.machines[PUMPJACK]
            # een pumpjack levert 10 * yield% per seconde; 100% is de aanname.
            # Olie valt buiten mining productivity.
            per_machine, naam, kw = 10.0, m.name, m.kw
        else:
            m = sol.book.machines[DRILL]
            per_machine = m.speed / res.get("mining_time", 1.0)
            per_machine *= 1.0 + mining_productivity
            naam, kw = m.name, m.kw
        exact = per_sec / per_machine
        aantal = math.ceil(exact - 1e-9)
        uit.append(MachineNeed(item, naam, exact, aantal, aantal * kw))
    return uit


# ------------------------------------------------------------------ voorraad
def bill_of_materials(book: RecipeBook, order: dict[str, float],
                      routes: dict[str, str] | None = None,
                      stop: set[str] | None = None) -> dict[str, float]:
    """Eenmalige materiaallijst: hoeveel grondstof kost het om dit te bouwen?

    Anders dan `solve` is dit geen doorstroming maar een hoeveelheid, dus geen
    stelsel maar een wandeling naar beneden. Bijproducten worden hier niet
    verrekend -- wie een silo bouwt geeft niet om de heavy oil die overblijft.
    """
    routes = routes or {}
    stop = stop or set()
    totaal: dict[str, float] = {}

    def zak(item: str, aantal: float, diepte: int = 0) -> None:
        if diepte > 50:
            raise RecursionError(f"cyclus rond {item!r}")
        if item in book.raw_items or item in stop:
            totaal[item] = totaal.get(item, 0.0) + aantal
            return
        kandidaten = book.producers.get(item, [])
        if not kandidaten:
            totaal[item] = totaal.get(item, 0.0) + aantal
            return
        naam = routes.get(item, kandidaten[0])
        r = book.recipes[naam]
        crafts = aantal / r.outputs[item]
        for ingredient, per_craft in r.inputs.items():
            zak(ingredient, crafts * per_craft, diepte + 1)

    for item, aantal in order.items():
        zak(item, aantal)
    return dict(sorted(totaal.items()))
