"""The basic chains, compared with what the game's numbers predict."""

import pytest

from game import chains
from game.world import Ore, World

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


# --- steel: the iron goes through two furnaces (todo 4.2c) ---

STEEL = [(0, False), (4, False), (4, True)]


@pytest.mark.parametrize("belt, corner", STEEL)
def test_steel_arrives_in_the_chest(w, belt, corner):
    w.reset(IRON)
    chest = chains.build(w, 4, 4, chains.layout(belt, corner, furnace=2))
    w.run(5 * MINUTE)
    contents = w.at(*chest)["contents"]
    assert set(contents) == {"steel-plate"}
    assert 11 <= contents["steel-plate"] <= 15


@pytest.mark.parametrize("belt, corner", STEEL)
def test_ore_never_gets_past_the_first_furnace(w, belt, corner):
    """An idle furnace uses up what arrives in the same tick, so its contents do
    not show everything that went in. What it makes does: that takes seconds."""
    w.reset(IRON)
    parts = chains.layout(belt, corner, furnace=2)
    chains.build(w, 4, 4, parts)
    first, second = ((4 + p.x, 4 + p.y) for p in parts if p.name == "stone-furnace")
    after_first = [(4 + p.x, 4 + p.y) for p in parts[-4:]]
    made, held = {first: set(), second: set()}, set()
    for _ in range(5 * MINUTE // 10):
        w.run(10)
        at = {(e["x"], e["y"]): e for e in w.state()}
        for furnace, recipes in made.items():
            recipes.add(at[furnace].get("recipe"))
        held.update(item for tile in after_first for item in at[tile]["contents"])
    assert made[first] - {None} == {"iron-plate"} and made[second] - {None} == {"steel-plate"}
    assert held == {"coal", "iron-plate", "steel-plate"}


@pytest.mark.parametrize("belt, corner", STEEL)
def test_bricks_arrive_in_the_chest(w, belt, corner):
    """Two stone each, so half of the 15 a minute."""
    w.reset([Ore("stone", 2, 3, 6, 4)])
    chest = chains.build(w, 4, 4, chains.layout(belt, corner, chains.SMELTED["stone-brick"]))
    w.run(3 * MINUTE)
    contents = w.at(*chest)["contents"]
    assert set(contents) == {"stone-brick"}
    assert 19 <= contents["stone-brick"] <= 22


def test_steel_chain_does_not_run_out_of_fuel(w):
    w.reset(IRON)
    chest = chains.build(w, 4, 4, chains.layout(4, furnace=2))
    w.run(20 * MINUTE)
    assert [e["name"] for e in w.state() if e.get("status") == "no_fuel"] == []
    assert w.at(*chest)["contents"]["steel-plate"] >= 55


@pytest.mark.parametrize("product", chains.PRODUCTS)
@pytest.mark.parametrize("belt", [0, 4])
def test_other_chains_do_not_notice_the_steel_research(w, lua, product, belt):
    outcomes = []
    try:
        for researched in ("false", "true"):
            lua(w, f"game.forces.player.technologies['steel-processing'].researched = {researched}")
            w.reset([Ore(chains.PRODUCTS[product], 2, 3, 6, 4)])
            chains.build(w, 4, 4, chains.layout(belt, furnace=product.endswith("-plate")))
            looks = []
            for _ in range(30):
                w.run(MINUTE // 10)
                looks.append(repr(w.state()))
            outcomes.append(looks)
    finally:
        World(w.rcon)  # researches it again
    assert outcomes[0] == outcomes[1]
