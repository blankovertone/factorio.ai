"""Invarianten van de receptengraaf en de rate-solver.

Hier komen straks alle machine-aantallen uit. Een fout van factor twee in
`solve` is met het blote oog niet te zien in een tabel met 1500 machines,
dus elke test legt een ratio vast die met de hand na te rekenen is.

De tests slaan zichzelf over als data/recipes-1.1.json er niet is; dat
bestand is gitignored (Wube's data) en wordt gebouwd met
`python scripts/architect/build_recipes.py`.
"""

import pytest

from architect import tree

pytestmark = pytest.mark.skipif(
    not tree.STANDAARD_PAD.exists(),
    reason="recipes-1.1.json ontbreekt -- draai scripts/architect/build_recipes.py")

# De cascade die niets laat ophopen; zie scripts/architect/rocket_plan.py
ROUTES = {
    "heavy-oil": "advanced-oil-processing",
    "light-oil": "heavy-oil-cracking",
    "petroleum-gas": "light-oil-cracking",
    "solid-fuel": "solid-fuel-from-light-oil",
}


@pytest.fixture(scope="module")
def boek():
    return tree.load()


def test_gear_ketting_is_twee_erts_per_tandwiel(boek):
    """1 gear = 2 plate = 2 ore. De kleinste keten die er is."""
    sol = tree.solve(boek, {"iron-gear-wheel": 1.0})
    assert sol.rates["iron-gear-wheel"] == pytest.approx(1.0)
    assert sol.rates["iron-plate"] == pytest.approx(2.0)
    assert sol.raw["iron-ore"] == pytest.approx(2.0)


def test_groen_circuit_koperverhouding(boek):
    """1 green circuit = 1 iron plate + 3 cable, en 1 plate geeft 2 cable."""
    sol = tree.solve(boek, {"electronic-circuit": 2.0})
    assert sol.raw["iron-ore"] == pytest.approx(2.0)
    assert sol.raw["copper-ore"] == pytest.approx(3.0)   # 6 cable = 3 plate


def test_stelsel_balanceert_elk_tussenproduct_op_nul(boek):
    """Alles wat niet gevraagd of gewonnen wordt, moet netto nul zijn.

    Dit is de eis die een boomwandeling niet kan waarmaken en die de reden
    is dat hier een stelsel staat: een bijproduct dat overblijft loopt vol.
    """
    sol = tree.solve(boek, {"rocket-part": 1 / 3}, ROUTES)
    for item, netto in sol.flows.items():
        if item in boek.raw_items:
            assert netto <= 1e-9, f"{item} wordt geproduceerd, niet gewonnen"
        elif item == "rocket-part":
            assert netto == pytest.approx(1 / 3)
        else:
            assert netto == pytest.approx(0.0, abs=1e-9), f"{item} loopt vol"


def test_heavy_oil_wordt_volledig_weggecrackt(boek):
    """Op het raketpad gebruikt niemand heavy oil, dus moet alles gecrackt.

    Zonder heavy-oil-cracking loopt de refinery vast op zijn eigen bijproduct.
    """
    sol = tree.solve(boek, {"rocket-part": 1 / 3}, ROUTES)
    geproduceerd = sol.rates["advanced-oil-processing"] * 25
    verbruikt = sol.rates["heavy-oil-cracking"] * 40
    assert geproduceerd == pytest.approx(verbruikt)


def test_rate_schaalt_lineair(boek):
    """Twee keer zo snel is twee keer zoveel erts -- geen schaalvoordeel."""
    een = tree.solve(boek, {"rocket-part": 1 / 3}, ROUTES)
    twee = tree.solve(boek, {"rocket-part": 2 / 3}, ROUTES)
    for item, v in een.raw.items():
        assert twee.raw[item] == pytest.approx(2 * v)


def test_meerdere_producenten_zonder_route_is_een_fout(boek):
    """Stil de eerste pakken verstopt precies de keuze die ertoe doet."""
    with pytest.raises(ValueError, match="producenten"):
        tree.solve(boek, {"rocket-part": 1.0})


def test_onbekende_route_wordt_geweigerd(boek):
    with pytest.raises(ValueError, match="maakt geen"):
        tree.solve(boek, {"solid-fuel": 1.0}, {"solid-fuel": "iron-plate"})


def test_machine_aantal_volgt_uit_speed_en_recepttijd(boek):
    """AM3 (speed 1,25) op gear (0,5s) doet 2,5 crafts/s -> 4 stuks voor 10/s."""
    sol = tree.solve(boek, {"iron-gear-wheel": 10.0})
    nodig = {m.recipe: m for m in tree.machines_needed(sol)}
    assert nodig["iron-gear-wheel"].machine == "assembling-machine-3"
    assert nodig["iron-gear-wheel"].exact == pytest.approx(4.0)
    assert nodig["iron-gear-wheel"].count == 4


def test_drills_volgen_uit_mining_speed(boek):
    """Electric drill: 0,5 mining_speed / 1,0 mining_time = 0,5 erts/s."""
    sol = tree.solve(boek, {"iron-plate": 10.0})
    drills = {m.recipe: m for m in tree.miners_needed(sol)}
    assert drills["iron-ore"].count == 20        # 10 erts/s / 0,5


def test_materiaallijst_is_een_hoeveelheid_geen_rate(boek):
    """De silo bouwen vraagt steen -- via concrete, en dat komt in geen
    enkele doorstroming voor."""
    lijst = tree.bill_of_materials(boek, {"rocket-silo": 1}, ROUTES)
    assert lijst["stone"] > 0
    assert lijst["iron-ore"] > 0


def test_speed_module_zit_op_het_kritieke_pad(boek):
    """rocket-control-unit = 1 processing-unit + 1 speed-module. De module
    is een ingredient van de raket, geen productiviteitskeuze."""
    rcu = boek.recipes["rocket-control-unit"]
    assert rcu.inputs == {"processing-unit": 1, "speed-module": 1}
    sol = tree.solve(boek, {"rocket-part": 1 / 3}, ROUTES)
    assert sol.rates["speed-module"] == pytest.approx(10 / 3)
