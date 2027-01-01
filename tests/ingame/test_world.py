import pytest

from game.world import EAST, NORTH, SOUTH, WEST, GameError, Ore

IRON = [Ore("iron-ore", 0, 0, 6, 6)]


def test_area_is_empty_after_reset(w):
    w.place("wooden-chest", 1, 1)
    w.reset()
    assert w.state() == []


def test_ore_from_the_previous_round_is_gone(w):
    w.reset(IRON)
    w.reset()
    assert w.place("burner-mining-drill", 1, 1).reason == "no ore"


def test_ore_outside_the_area(w):
    with pytest.raises(GameError, match="outside the area"):
        w.reset([Ore("iron-ore", 30, 0, 6, 6)])


@pytest.mark.parametrize("name, x, y, reason", [
    ("does-not-exist", 1, 1, "unknown"),
    ("wooden-chest", 32, 0, "outside the area"),
    ("wooden-chest", -1, 0, "outside the area"),
    ("stone-furnace", 31, 0, "outside the area"),
    ("stone-furnace", 9, 9, "occupied"),
    ("burner-mining-drill", 20, 20, "no ore"),
])
def test_reason_when_placing_fails(w, name, x, y, reason):
    assert w.place("wooden-chest", 10, 10).ok
    r = w.place(name, x, y)
    assert (r.ok, r.reason) == (False, reason)
    assert len(w.state()) == 1


def test_the_same_thing_again_is_occupied(w):
    w.place("transport-belt", 5, 5, EAST)
    assert w.place("transport-belt", 5, 5, EAST).reason == "occupied"
    assert w.at(5, 5)["direction"] == EAST


def test_position_is_the_top_left_tile(w):
    w.place("stone-furnace", 0, 0)
    e = w.at(1, 1)
    assert (e["name"], e["x"], e["y"], e["w"], e["h"]) == ("stone-furnace", 0, 0, 2, 2)
    assert w.at(2, 2) is None


@pytest.mark.parametrize("direction, source, target", [
    (NORTH, (10, 11), (10, 9)), (EAST, (9, 10), (11, 10)),
    (SOUTH, (10, 9), (10, 11)), (WEST, (11, 10), (9, 10)),
])
def test_inserter_points_to_where_it_delivers(w, direction, source, target):
    r = w.place("burner-inserter", 10, 10, direction)
    assert (r.input, r.output) == (source, target)
    assert w.at(10, 10)["direction"] == direction


@pytest.mark.parametrize("direction", [NORTH, EAST, SOUTH, WEST])
def test_drill_outputs_on_the_side_it_faces(w, direction):
    w.reset(IRON)
    x, y = w.place("burner-mining-drill", 2, 2, direction).output
    side = {NORTH: y == 1, EAST: x == 4, SOUTH: y == 4, WEST: x == 1}
    assert side[direction]


def test_insert(w):
    w.place("stone-furnace", 5, 5)
    assert w.insert(5, 5, "coal", 5).count == 5
    assert w.at(5, 5)["contents"] == {"coal": 5}
    assert w.insert(5, 5, "wooden-chest", 1).reason == "not accepted"
    assert w.insert(5, 5, "does-not-exist", 1).reason == "unknown"
    assert w.insert(20, 20, "coal", 1).reason == "empty"


def test_remove(w):
    w.place("wooden-chest", 5, 5)
    assert w.remove(5, 5).ok
    assert w.remove(5, 5).reason == "empty"


def test_status_says_why_something_is_idle(w):
    w.reset(IRON)
    w.place("burner-mining-drill", 2, 2, EAST)
    w.run(60)
    assert w.at(2, 2)["status"] == "no_fuel"
