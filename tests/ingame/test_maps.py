"""Todo 2.6: the plate chain on ten real Factorio maps."""

import pytest

from game import chains
from game.world import GameError, World


@pytest.mark.parametrize("number", range(1, 11))
def test_plates_on_a_real_map(w, number):
    m = World.map(w.rcon, number)
    m.clear()
    chest = chains.build_on_map(m)
    m.run(3600)
    contents = m.at(*chest)["contents"]
    m.clear()
    assert set(contents) == {"iron-plate"}
    assert 12 <= contents["iron-plate"] <= 14


@pytest.mark.parametrize("number", range(1, 11))
def test_drill_gets_enough_ore(w, number):
    """Koen, 2026-12-31: on maps 6 and 7 the ore was used up. A chain made 312
    plates in about 20 minutes; twice that is a clear margin."""
    m = World.map(w.rcon, number)
    chains.build_on_map(m)
    drill = next(e for e in m.state() if e["name"] == "burner-mining-drill")
    under = sum(o["amount"] for o in m.ores()
                if 0 <= o["x"] - drill["x"] < 2 and 0 <= o["y"] - drill["y"] < 2)
    print(f"map {number}: {under} ore under the drill")
    assert under >= 2 * 312


def test_maps_differ_and_stay_the_same(w):
    maps = [World.map(w.rcon, n) for n in range(1, 11)]
    assert len({repr(m.terrain()) for m in maps}) == 10
    assert maps[0].terrain() == World.map(w.rcon, 1).terrain()


def test_clear_leaves_the_terrain_alone(w):
    m = World.map(w.rcon, 2)
    m.clear()
    before = m.terrain()
    assert m.place("wooden-chest", *chains.spot_on_map(m)).ok
    assert m.terrain() != before
    m.clear()
    assert m.terrain() == before


def test_real_map_is_never_flattened(w):
    with pytest.raises(GameError, match="never flattened"):
        World.map(w.rcon, 1).reset()


@pytest.mark.parametrize("resource", ["copper-ore", "coal", "stone"])
def test_same_number_is_the_same_map_for_every_resource(w, resource):
    iron, other = World.map(w.rcon, 4), World.map(w.rcon, 4, resource=resource)
    same_place = World(w.rcon, other.x0, other.y0, 64, 64, iron.surface)
    assert same_place.terrain() == other.terrain() and same_place.ores() == other.ores()
    assert other.ores() != iron.ores()


def test_unknown_resource(w):
    with pytest.raises(GameError, match="unknown resource: wood"):
        World.map(w.rcon, 1, resource="wood")
