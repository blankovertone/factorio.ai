"""The free machines we measure with must themselves not be the limit."""

import pytest

from game import rig
from game.world import EAST, NORTH, SOUTH, WEST


@pytest.mark.parametrize("direction, step", [(NORTH, (0, -1)), (EAST, (1, 0)), (SOUTH, (0, 1)), (WEST, (-1, 0))])
def test_supply_and_drain_move_a_full_belt(w, direction, step):
    spots = [(15 + step[0] * i, 15 + step[1] * i) for i in range(5)]
    for spot in spots:
        w.place("transport-belt", *spot, direction)
    rig.supply(w, *spots[0], direction)
    chest = rig.counting_drain(w, *spots[-1], direction)
    w.run(600)
    before, looks = w.at(*chest)["contents"]["copper-cable"], []
    for _ in range(100):
        w.run(36)
        looks.append(w.at(*spots[2]))
    assert abs(w.at(*chest)["contents"]["copper-cable"] - before - rig.FULL_BELT) <= 2
    flow = rig.lane_flow(looks)
    assert flow["left"] == pytest.approx(rig.FULL_LANE, rel=0.02)
    assert flow["right"] == pytest.approx(rig.FULL_LANE, rel=0.02)


def test_drain_never_fills_up(w):
    for x in range(10, 14):
        w.place("transport-belt", x, 10, EAST)
    rig.supply(w, 10, 10, EAST)
    rig.drain(w, 13, 10, EAST)
    w.run(20 * rig.MINUTE)
    w.reset()  # the free machines disappear like everything else
    assert w.state() == []


def test_power_feeds_an_electric_inserter(w):
    w.place("wooden-chest", 10, 10)
    w.insert(10, 10, "coal", 5)
    w.place("inserter", 11, 10, EAST)
    w.place("wooden-chest", 12, 10)
    w.place("small-electric-pole", 11, 11)
    rig.power(w, 11, 12)
    w.run(600)
    assert w.at(12, 10)["contents"] == {"coal": 5}
