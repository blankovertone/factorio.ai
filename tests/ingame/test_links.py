"""How buildings are connected, what they are made of and what passes through."""

import pytest

from game import chains
from game.world import EAST, NORTH, SOUTH, GameError, Ore


def test_links_follow_the_product_through_the_chain(w):
    w.reset([Ore("iron-ore", 4, 4, 2, 2)])
    parts = chains.layout(3, corner=True, furnace=True)
    chains.build(w, 4, 4, parts)
    tiles = [(p.x + 4, p.y + 4) for p in parts]
    assert sorted(w.links()) == sorted(zip(tiles, tiles[1:]))


def test_links_of_belts(w):
    w.place("underground-belt", 5, 5, EAST, "entrance")
    w.place("underground-belt", 10, 5, EAST, "exit")
    w.place("transport-belt", 11, 5, SOUTH)
    w.place("transport-belt", 12, 6, EAST)  # beside it, not connected
    w.place("transport-belt", 10, 6, EAST)
    w.place("transport-belt", 11, 6, SOUTH)  # gets something from above and from the side
    w.place("transport-belt", 11, 8, NORTH)
    w.place("transport-belt", 11, 7, SOUTH)  # head-on
    assert sorted(w.links()) == [((5, 5), (10, 5)), ((10, 5), (11, 5)), ((10, 6), (11, 6)), ((11, 5), (11, 6)),
                                 ((11, 6), (11, 7))]


def test_fuel_is_not_a_link(w):
    w.place("wooden-chest", 5, 5)
    w.place("burner-inserter", 6, 5, EAST)
    w.place("burner-inserter", 7, 5, EAST)
    assert w.links() == [((5, 5), (6, 5))]


def test_raw_material(w):
    assert w.raw_material(["iron-gear-wheel", "coal", "copper-cable"]) == {"iron-gear-wheel": 2, "coal": 1, "copper-cable": 0.5}
    with pytest.raises(GameError, match="unknown: nonsense"):
        w.raw_material(["nonsense"])


@pytest.mark.parametrize("item", ["iron-ore", "coal"])
def test_count_what_inserters_take_out(w, item):
    w.place("wooden-chest", 5, 5)
    w.insert(5, 5, item, 500)
    for x, direction in ((6, EAST), (4, 6)):
        w.place("burner-inserter", x, 5, direction)
        w.insert(x, 5, "coal", 5)
        w.place("wooden-chest", x + (1 if direction == EAST else -1), 5)
    w.place("burner-inserter", 5, 4, SOUTH)  # brings, does not take
    taken = w.run_and_count(3600, 5, 5, item)
    assert taken == 500 - w.at(5, 5)["contents"][item] and taken > 60
    assert w.run_and_count(60, 20, 20, item) == 0


def test_run_and_count_lets_exactly_that_time_pass(w):
    w.place("wooden-chest", 5, 5)
    w.place("burner-inserter", 6, 5, EAST)
    start = w.tick()
    w.run_and_count(90, 5, 5, "coal")
    assert w.tick() - start == 90


def test_blocked_is_what_can_never_be_built_on(w, lua):
    assert w.add_obstacle("water", 3, 3).ok and w.add_obstacle("tree", 5, 3).ok and w.add_obstacle("cliff", 10, 10).ok
    w.place("wooden-chest", 7, 3)
    # Something else that a player cannot take away, with another letter.
    lua(w, f"s.create_entity{{name = 'crash-site-spaceship-wreck-big-1', force = 'neutral', "
           f"position = {{{w.x0 + 20}, {w.y0 + 20}}}}}")
    tiles = w.tiles()
    assert (tiles["ground"], tiles["ore"]) == w.terrain()
    for ground, blocked in zip(tiles["ground"], tiles["blocked"]):
        assert len(ground) == len(blocked)
        for g, b in zip(ground, blocked):
            assert b == ("1" if g in "~C" else "0") or g == "T"
    assert tiles["blocked"][3][5] == "0" and tiles["blocked"][20][20] == "1"
    assert w.remove(20, 20).reason == "empty" and w.place("wooden-chest", 20, 20).reason
