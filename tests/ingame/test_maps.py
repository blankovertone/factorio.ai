"""Todo 2.6 and 4.1a: every chain on ten real Factorio maps."""

import pytest

from game import chains
from game.world import GameError, World


RAW = ["iron-ore", "copper-ore", "coal", "stone"]
PLATES = ["iron-plate", "copper-plate"]
CHAINS = ([(product, belt, False) for product in RAW + PLATES for belt in (0, 4)]
          + [(product, 4, True) for product in RAW + PLATES])


@pytest.mark.parametrize("number", range(1, 11))
@pytest.mark.parametrize("product, belt, corner", CHAINS)
def test_chain_on_a_real_map(w, number, product, belt, corner):
    m = World.map(w.rcon, number, resource=chains.PRODUCTS[product])
    chest = chains.build_on_map(m, product, belt, corner)
    # Koen, 2026-12-31: on maps 6 and 7 the ore was used up. A chain made 312
    # plates in about 20 minutes; twice that is a clear margin.
    drill = next(e for e in m.state() if e["name"] == "burner-mining-drill")
    under = sum(o["amount"] for o in m.ores()
                if 0 <= o["x"] - drill["x"] < 2 and 0 <= o["y"] - drill["y"] < 2)
    m.run(3600)
    contents = m.at(*chest)["contents"]
    m.clear()
    print(f"map {number}, {product}: {contents}, {under} under the drill")
    assert set(contents) == {product}
    assert 11 <= contents[product] <= 15
    assert under >= 2 * 312


@pytest.mark.parametrize("number", range(1, 11))
@pytest.mark.parametrize("product, minutes", [("steel-plate", 5), ("stone-brick", 2)])
def test_steel_and_bricks_on_a_real_map(w, number, product, minutes):
    m = World.map(w.rcon, number, resource=chains.ORES[product])
    chest = chains.build_on_map(m, product, belt=4)
    m.run(minutes * 3600)
    contents = m.at(*chest)["contents"]
    m.clear()
    assert set(contents) == {product}
    assert 11 <= contents[product] <= 15


@pytest.mark.parametrize("resource", ["copper-ore", "coal", "stone"])
def test_same_number_is_the_same_map_for_every_resource(w, resource):
    iron, other = World.map(w.rcon, 4), World.map(w.rcon, 4, resource=resource)
    same_place = World(w.rcon, other.x0, other.y0, 64, 64, iron.surface)
    assert same_place.terrain() == other.terrain() and same_place.ores() == other.ores()
    assert other.ores() != iron.ores()


def test_unknown_resource(w):
    with pytest.raises(GameError, match="unknown resource: wood"):
        World.map(w.rcon, 1, resource="wood")


def test_maps_differ_and_stay_the_same(w):
    maps = [World.map(w.rcon, n) for n in range(1, 11)]
    assert len({repr(m.terrain()) for m in maps}) == 10
    assert maps[0].terrain() == World.map(w.rcon, 1).terrain()


def test_clear_leaves_the_terrain_alone(w):
    m = World.map(w.rcon, 2)
    m.clear()
    before = m.terrain()
    assert m.place("wooden-chest", *chains.spot_on_map(m, chains.layout())).ok
    assert m.terrain() != before
    m.clear()
    assert m.terrain() == before


def test_real_map_is_never_flattened(w):
    with pytest.raises(GameError, match="never flattened"):
        World.map(w.rcon, 1).reset()
