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


def test_maps_differ_and_stay_the_same(w):
    maps = [World.map(w.rcon, n) for n in range(1, 11)]
    assert len({repr(m.terrain()) for m in maps}) == 10
    assert maps[0].terrain() == World.map(w.rcon, 1).terrain()


def test_clear_leaves_the_terrain_alone(w):
    m = World.map(w.rcon, 2)
    m.clear()
    before = m.terrain()
    assert m.place("wooden-chest", *chains.find_spot(*before)).ok
    assert m.terrain() != before
    m.clear()
    assert m.terrain() == before


def test_real_map_is_never_flattened(w):
    with pytest.raises(GameError, match="never flattened"):
        World.map(w.rcon, 1).reset()
