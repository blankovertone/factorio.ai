"""Invarianten van de blok-planner.

De drie regels uit architect/block.py zijn afgeleid uit één oefening op green
circuits. Deze tests leggen vast dat ze op zichzelf staan: ze gelden voor elk
recept, en de blok-indeling komt op hetzelfde machine-aantal uit als de
rate-solver die niets van blokken weet.
"""

import pytest

from architect import block, tree

pytestmark = pytest.mark.skipif(
    not tree.STANDAARD_PAD.exists(),
    reason="recipes-1.1.json ontbreekt -- draai scripts/architect/build_recipes.py")

ROUTES = {"heavy-oil": "advanced-oil-processing",
          "light-oil": "heavy-oil-cracking",
          "petroleum-gas": "light-oil-cracking",
          "solid-fuel": "solid-fuel-from-light-oil"}


@pytest.fixture(scope="module")
def boek():
    return tree.load()


@pytest.fixture(scope="module")
def raketplan(boek):
    return tree.solve(boek, {"rocket-part": 100 / 3600}, ROUTES)


# ------------------------------------------------------- regel 1: expansie
def test_cable_zet_uit_en_hoort_dus_lokaal(boek):
    """1 koperplaat wordt 2 cable: transporteren kost dubbel zoveel belt."""
    assert block.expansion(boek, boek.recipes["copper-cable"]) == pytest.approx(2.0)


def test_circuits_krimpen_en_horen_dus_centraal(boek):
    """4 items in, 1 uit. Zo'n product vervoer je liever dan zijn onderdelen."""
    assert block.expansion(boek, boek.recipes["electronic-circuit"]) < 1.0


def test_recept_zonder_vaste_invoer_hoort_altijd_bij_de_afnemer(boek):
    """Solid fuel komt puur uit light oil -- die pipe ligt er toch al."""
    assert block.expansion(boek, boek.recipes["solid-fuel-from-light-oil"]) == float("inf")


def test_precies_twee_recepten_op_het_raketpad_zetten_uit(boek, raketplan):
    """De regel is scherp: hij wijst er twee aan, niet de helft."""
    uitzetters = {n for n in raketplan.rates
                  if 1.0 < block.expansion(boek, boek.recipes[n]) < float("inf")}
    assert uitzetters == {"copper-cable", "plastic-bar"}


# --------------------------------------------------- regel 2: koppelratio
def test_cable_in_circuits_is_drie_op_twee(boek):
    """Het klassieke green-circuit-getal, nu afgeleid in plaats van geteld."""
    m = boek.machines["assembling-machine-3"]
    r = block.koppelratio(boek, boek.recipes["electronic-circuit"],
                          boek.recipes["copper-cable"], "copper-cable", m, m)
    assert r == pytest.approx(1.5)
    assert block._breuk(r) == "3 : 2"


def test_koppelratio_is_tier_onafhankelijk_bij_gelijke_tiers(boek):
    """Bij gelijke tiers valt de crafting speed aan beide kanten weg."""
    waarden = {block.koppelratio(boek, boek.recipes["electronic-circuit"],
                                 boek.recipes["copper-cable"], "copper-cable",
                                 boek.machines[t], boek.machines[t])
               for t in ("assembling-machine-1", "assembling-machine-2",
                         "assembling-machine-3")}
    assert len(waarden) == 1


# --------------------------------------------------------- het blokplan
def test_green_circuit_blok_haalt_cable_naar_binnen(boek):
    p = block.plan(boek, "electronic-circuit", 10.8333, routes=ROUTES)
    assert p.internal == {"copper-cable": "copper-cable"}
    assert p.ratios["copper-cable"] == "3 : 2"
    assert {q.item for q in p.inputs} == {"copper-plate", "iron-plate"}
    assert [q.item for q in p.outputs] == ["electronic-circuit"]


def test_fluids_gaan_in_pipes_en_niet_in_beltlijnen(boek):
    """Een blok met een fluid-poort krijgt er geen belt voor."""
    p = block.plan(boek, "sulfuric-acid", 1.0, routes=ROUTES)
    fluids = {q.item for q in p.ports if q.fluid}
    assert fluids
    assert len(p.pipes) == len(fluids)
    for lijn in p.lijnen:
        for f in fluids:
            assert f not in lijn


def test_elk_blok_van_het_raketpad_laat_zich_plannen(boek, raketplan):
    """Geen enkel recept mag de planner laten struikelen."""
    for naam, crafts in raketplan.rates.items():
        r = boek.recipes[naam]
        product = next(iter(r.outputs))
        p = block.plan(boek, product, crafts * r.outputs[product], routes=ROUTES)
        assert p.n_machines >= 1
        assert p.outputs


def test_blokindeling_komt_op_hetzelfde_uit_als_de_rate_solver(boek, raketplan):
    """De sterkste invariant die er is.

    `tree.solve` weet niets van blokken en `block.plan` niets van de rest van
    de fabriek. Tellen ze niet hetzelfde, dan verschuift internalisering
    machines in plaats van ze te verplaatsen -- en dan klopt een van beide.
    """
    plannen = {}
    for naam, crafts in raketplan.rates.items():
        r = boek.recipes[naam]
        product = next(iter(r.outputs))
        plannen[product] = block.plan(boek, product, crafts * r.outputs[product],
                                      routes=ROUTES)

    afnemers, intern_bij = {}, {}
    for product, p in plannen.items():
        for q in p.inputs:
            afnemers.setdefault(q.item, set()).add(product)
        for item in p.internal:
            intern_bij.setdefault(item, set()).add(product)
    vervallen = {i for i, waar in intern_bij.items()
                 if afnemers.get(i, set()) <= waar}

    via_blokken = sum(p.n_machines for k, p in plannen.items() if k not in vervallen)
    via_solver = sum(m.count for m in tree.machines_needed(raketplan))
    assert via_blokken == via_solver
