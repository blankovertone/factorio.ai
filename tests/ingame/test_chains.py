"""The basic chains, compared with what the game's numbers predict."""

import pytest

from game import chains
from game.world import Ore

IRON = [Ore("iron-ore", 2, 3, 6, 4)]
MINUTE = 3600


def belt_corner_chest(w, x, y):
    return chains.drill_belt_chest(w, x, y, corner=True)


def belt_corner_furnace_chest(w, x, y):
    return chains.drill_belt_furnace_chest(w, x, y, corner=True)


@pytest.mark.parametrize("chain, item, at_least, at_most", [
    # Burner drill: 0.25 ore per second, so 15 per minute.
    (chains.drill_chest, "iron-ore", 14, 15),
    # Belt, inserter and furnace keep a few items under way at the start.
    (chains.drill_belt_chest, "iron-ore", 12, 14),
    (belt_corner_chest, "iron-ore", 12, 14),
    (chains.drill_furnace_chest, "iron-plate", 12, 14),
    # Two inserters and a belt: a few more on their way.
    (chains.drill_belt_furnace_chest, "iron-plate", 11, 14),
    (belt_corner_furnace_chest, "iron-plate", 11, 14),
])
def test_chain_delivers_what_the_game_predicts(w, chain, item, at_least, at_most):
    w.reset(IRON)
    chest = chain(w, 4, 4)
    w.run(MINUTE)
    contents = w.at(*chest)["contents"]
    assert set(contents) == {item}
    assert at_least <= contents[item] <= at_most


@pytest.mark.parametrize("chain", [chains.drill_belt_chest, chains.drill_furnace_chest,
                                   belt_corner_furnace_chest])
def test_same_actions_same_result(w, chain):
    """Goal of todo step 1: 100 resets, exactly the same every time."""
    outcomes = set()
    for _ in range(50):
        w.reset(IRON)
        chain(w, 4, 4)
        w.run(900)
        outcomes.add(repr(w.state()))
    assert len(outcomes) == 1


@pytest.mark.parametrize("chain", [chains.drill_chest, chains.drill_belt_chest, chains.drill_furnace_chest,
                                   chains.drill_belt_furnace_chest, belt_corner_furnace_chest])
def test_chain_does_not_run_out_of_fuel(w, chain):
    """Koen, 2026-12-31: the inserters stopped because they only got 1 coal."""
    w.reset(IRON)
    chain(w, 4, 4)
    w.run(20 * MINUTE)
    assert [e["name"] for e in w.state() if e.get("status") == "no_fuel"] == []


@pytest.mark.parametrize("product, ore", chains.PRODUCTS.items())
@pytest.mark.parametrize("belt", [0, 4])
def test_every_product_on_the_grass_field(w, product, ore, belt):
    w.reset([Ore(ore, 2, 3, 6, 4)])
    chest = chains.build(w, 4, 4, chains.layout(belt, furnace=product.endswith("-plate")))
    w.run(MINUTE)
    contents = w.at(*chest)["contents"]
    assert set(contents) == {product}
    assert 11 <= contents[product] <= 15


@pytest.mark.parametrize("length", [1, 2, 12])
def test_belt_length_can_be_chosen(w, length):
    w.reset(IRON)
    chest = chains.drill_belt_furnace_chest(w, 4, 4, length)
    assert chest == (4 + 2 + length + 1 + 2 + 1, 4)
    w.run(2 * MINUTE)
    assert w.at(*chest)["contents"]["iron-plate"] >= 20
