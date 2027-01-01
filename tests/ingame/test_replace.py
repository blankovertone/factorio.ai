"""Placing over what stands there already, as a player does: it turns, or a belt
and an underground end change places. Everything else stays occupied."""

import pytest

from game.world import EAST, NORTH, SOUTH, WEST, Ore


def belt_with_ore(w, lua, x=5, y=5):
    """Two ore on each lane, without letting time pass."""
    assert w.place("transport-belt", x, y, EAST).ok
    lua(w, f"local b = s.find_entity('transport-belt', {{{w.x0 + x} + 0.5, {w.y0 + y} + 0.5}}) "
           "for i = 1, 2 do for _, at in pairs{0.3, 0.7} do b.get_transport_line(i).insert_at(at, {name = 'iron-ore'}) end end")
    assert w.at(x, y)["contents"] == {"iron-ore": 4}


@pytest.mark.parametrize("direction", [NORTH, SOUTH, WEST])
def test_a_belt_turns_with_what_lies_on_it(w, lua, direction):
    belt_with_ore(w, lua)
    assert w.place("transport-belt", 5, 5, direction).ok
    (e,) = w.state()
    assert (e["direction"], e["contents"]) == (direction, {"iron-ore": 4})
    assert w.ground_items() == []


def test_an_inserter_turns_and_keeps_its_fuel_and_its_hand(w):
    w.place("wooden-chest", 4, 5)
    w.insert(4, 5, "iron-ore", 10)
    w.place("burner-inserter", 5, 5, EAST)
    w.insert(5, 5, "coal", 5)
    w.run(120)
    before = w.at(5, 5)
    assert before["contents"]["iron-ore"] == 1
    r = w.place("burner-inserter", 5, 5, SOUTH)
    assert (r.ok, r.input, r.output) == (True, (5, 4), (5, 6))
    after = w.at(5, 5)
    assert after["direction"] == SOUTH
    assert [after[k] for k in ("contents", "fuel", "burning")] == [before[k] for k in ("contents", "fuel", "burning")]


def test_a_drill_turns_and_keeps_its_coal_also_when_the_ore_is_gone(w, lua):
    w.reset([Ore("iron-ore", 10, 10, 2, 2)])
    w.place("burner-mining-drill", 10, 10, EAST)
    w.insert(10, 10, "coal", 5)
    lua(w, "for _, e in pairs(s.find_entities_filtered{name = 'iron-ore'}) do e.destroy() end")
    r = w.place("burner-mining-drill", 10, 10, SOUTH)
    assert (r.ok, r.output) == (True, (11, 12))
    assert (w.at(10, 10)["direction"], w.at(10, 10)["fuel"]) == (SOUTH, {"coal": 5})


def test_only_the_same_tiles_count_as_turning(w):
    """One tile further it would be a move."""
    w.reset([Ore("iron-ore", 8, 8, 8, 8)])
    w.place("burner-mining-drill", 10, 10, EAST)
    for x, y in ((11, 10), (10, 11), (9, 10)):
        assert w.place("burner-mining-drill", x, y, SOUTH).reason == "occupied"
    assert w.at(10, 10)["direction"] == EAST


def test_a_splitter_only_turns_around_and_gets_the_priorities_that_are_asked(w):
    w.place("splitter", 5, 5, NORTH, input_priority="left", output_priority="right")
    assert w.place("splitter", 5, 5, EAST).reason == "occupied"  # it would cover other tiles
    assert w.place("splitter", 5, 5, SOUTH, output_priority="left").ok
    (e,) = w.state()
    assert (e["direction"], e.get("input_priority"), e.get("output_priority")) == (SOUTH, None, "left")


@pytest.mark.parametrize("end", ["entrance", "exit"])
@pytest.mark.parametrize("direction", [EAST, SOUTH])
def test_a_belt_becomes_an_underground_end_and_a_belt_again(w, lua, end, direction):
    """What lay on it is gone, as with remove: a player would have it in hand."""
    belt_with_ore(w, lua)
    assert w.place("underground-belt", 5, 5, direction, end).ok
    (e,) = w.state()
    assert (e["name"], e["direction"], e["underground"], e["contents"]) == ("underground-belt", direction, end, {})
    assert w.place("transport-belt", 5, 5, WEST).ok
    (e,) = w.state()
    assert (e["name"], e["direction"], e["contents"]) == ("transport-belt", WEST, {})
    assert w.ground_items() == []  # no free belt beside it either


def test_the_other_underground_end_stays_and_is_alone(w):
    w.place("underground-belt", 5, 5, EAST, "entrance")
    w.place("underground-belt", 9, 5, EAST, "exit")
    assert w.links() == [((5, 5), (9, 5))]
    assert w.place("transport-belt", 5, 5, EAST).ok
    assert w.links() == []
    assert (w.at(9, 5)["direction"], w.at(9, 5)["underground"]) == (EAST, "exit")
    assert w.place("underground-belt", 5, 5, EAST, "entrance").ok
    assert w.links() == [((5, 5), (9, 5))]


@pytest.mark.parametrize("paired", [False, True])
@pytest.mark.parametrize("direction, end", [(WEST, "exit"), (WEST, "entrance"), (SOUTH, "entrance"), (EAST, "exit"),
                                            (EAST, "entrance")])
def test_an_underground_end_does_not_turn(w, paired, direction, end):
    """The game refuses it too. With R both ends would turn around."""
    w.place("underground-belt", 5, 5, EAST, "entrance")
    if paired:
        w.place("underground-belt", 9, 5, EAST, "exit")
    before = w.state()
    assert w.place("underground-belt", 5, 5, direction, end).reason == "occupied"
    assert w.state() == before


@pytest.mark.parametrize("old, new", [
    ("wooden-chest", "wooden-chest"), ("wooden-chest", "iron-chest"), ("stone-furnace", "stone-furnace"),
    ("stone-furnace", "steel-furnace"), ("burner-inserter", "inserter"), ("transport-belt", "splitter"),
    ("transport-belt", "burner-inserter"), ("burner-inserter", "transport-belt"), ("wooden-chest", "transport-belt"),
    ("assembling-machine-1", "assembling-machine-1"),
])
def test_everything_else_is_occupied(w, old, new):
    """Also what the game itself would replace: a chest or furnace holds product."""
    assert w.place(old, 5, 5).ok
    if old in ("wooden-chest", "stone-furnace"):
        w.insert(5, 5, "coal", 7)
    before = w.state()
    for direction in (EAST, SOUTH):
        assert w.place(new, 5, 5, direction).reason == "occupied"
    assert w.state() == before


def test_a_faster_belt_replaces_a_slow_one(w):
    w.place("transport-belt", 5, 5, EAST)
    assert w.place("fast-transport-belt", 5, 5, EAST).ok
    assert w.place("fast-underground-belt", 5, 5, SOUTH).ok
    (e,) = w.state()
    assert (e["name"], e["direction"]) == ("fast-underground-belt", SOUTH)


def test_a_belt_of_somebody_else_is_not_ours_to_turn(w, lua):
    lua(w, f"s.create_entity{{name = 'transport-belt', force = 'neutral', direction = 2, position = {{{w.x0} + 5.5, {w.y0} + 5.5}}}}")
    assert w.place("transport-belt", 5, 5, SOUTH).reason == "blocked"
    assert w.place("underground-belt", 5, 5, SOUTH).reason == "blocked"
    assert lua(w, "rcon.print(s.find_entities_filtered{type = 'transport-belt'}[1].direction)") == "2"


def test_ore_flows_through_the_bend(w):
    """The bend of Koen: one action on the last belt, one more belt."""
    w.reset([Ore("iron-ore", 2, 4, 2, 2)])
    w.place("burner-mining-drill", 2, 4, EAST)
    w.insert(2, 4, "coal", 5)
    for x in (4, 5, 6):
        w.place("transport-belt", x, 4, EAST)
    w.run(600)
    assert w.place("transport-belt", 6, 4, SOUTH).ok
    assert w.place("transport-belt", 6, 5, SOUTH).ok
    w.run(600)
    assert w.at(6, 5)["contents"]["iron-ore"] >= 2
