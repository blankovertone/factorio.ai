"""A splitter takes two belts next to each other, in every direction."""

import pytest

from game import rig
from game.world import EAST, NORTH, SOUTH, WEST, GameError

# Direction, the step along it, and the step from the left half to the right half.
WAYS = [(NORTH, (0, -1), (1, 0)), (EAST, (1, 0), (0, 1)), (SOUTH, (0, 1), (-1, 0)), (WEST, (-1, 0), (0, -1))]


def splitter_with_belts(w, direction, along, across, **options):
    """Belt -> left half of a splitter -> two belts. Returns those two belts."""
    left, right = (15, 15), (15 + across[0], 15 + across[1])
    corner = min(left[0], right[0]), min(left[1], right[1])
    assert w.place("splitter", *corner, direction, **options).ok
    assert w.place("transport-belt", left[0] - along[0], left[1] - along[1], direction).ok
    after = [(x + along[0], y + along[1]) for x, y in (left, right)]
    for spot in after:
        assert w.place("transport-belt", *spot, direction).ok
    return corner, (left[0] - along[0], left[1] - along[1]), after


@pytest.mark.parametrize("direction, along, across", WAYS)
def test_splitter_is_two_wide_and_shares_equally(w, direction, along, across):
    corner, before, after = splitter_with_belts(w, direction, along, across)
    splitter = w.at(*corner)
    assert (splitter["name"], splitter["direction"]) == ("splitter", direction)
    assert (splitter["w"], splitter["h"]) == ((2, 1) if direction in (NORTH, SOUTH) else (1, 2))
    assert w.at(corner[0] + abs(across[0]), corner[1] + abs(across[1])) == splitter
    assert sorted(w.links()) == sorted([(before, corner)] + [(corner, spot) for spot in after])

    rig.supply(w, *before, direction)
    chests = [rig.counting_drain(w, *spot, direction) for spot in after]
    w.run(rig.MINUTE)
    left, right = (sum(w.at(*chest)["contents"].values()) for chest in chests)
    assert left > 400 and abs(left - right) <= 2
    lanes = w.at(*corner)["lanes"]
    assert sum(lanes["left"].values()) > 0 and sum(lanes["right"].values()) > 0


@pytest.mark.parametrize("direction, along, across", WAYS)
@pytest.mark.parametrize("side", ["left", "right"])
def test_output_priority_sends_everything_to_one_side(w, direction, along, across, side):
    corner, before, after = splitter_with_belts(w, direction, along, across, output_priority=side)
    assert w.at(*corner)["output_priority"] == side
    assert "input_priority" not in w.at(*corner)
    rig.supply(w, *before, direction)
    chests = [rig.counting_drain(w, *spot, direction) for spot in after]
    w.run(rig.MINUTE)
    counts = dict(zip(("left", "right"), (sum(w.at(*chest)["contents"].values()) for chest in chests)))
    assert counts[side] > 800
    assert sum(counts.values()) == counts[side]


@pytest.mark.parametrize("side, wins", [("left", "copper-cable"), ("right", "iron-gear-wheel")])
def test_input_priority_takes_one_side_first(w, side, wins):
    assert w.place("splitter", 15, 15, SOUTH, input_priority=side).ok
    for x, item in (16, "copper-cable"), (15, "iron-gear-wheel"):  # going south, left is east
        w.place("transport-belt", x, 14, SOUTH)
        rig.supply(w, x, 14, SOUTH, item)
    w.place("transport-belt", 15, 16, SOUTH)
    chest = rig.counting_drain(w, 15, 16, SOUTH)
    w.run(rig.MINUTE)
    assert w.at(15, 15)["input_priority"] == side
    contents = w.at(*chest)["contents"]
    assert contents[wins] > 0.95 * sum(contents.values()) > 0


def test_only_a_splitter_has_a_priority(w):
    assert w.place("transport-belt", 5, 5, EAST, output_priority="left").reason == "invalid priority"
    assert w.place("splitter", 5, 5, EAST, output_priority="up").reason == "invalid priority"
    assert w.place("splitter", 5, 5, EAST, input_priority="up").reason == "invalid priority"
    assert w.state() == []


def test_belt_specs(w):
    assert w.belt_specs("transport-belt")["speed"] * 8 * rig.MINUTE == rig.FULL_BELT
    assert w.belt_specs("underground-belt")["reach"] == 5
    assert w.belt_specs("fast-underground-belt")["reach"] == 7
    with pytest.raises(GameError, match="not a belt"):
        w.belt_specs("stone-furnace")
