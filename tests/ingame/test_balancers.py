"""What each balancer does in the game, with the function that judges them."""

import pytest

from game import balancers, rig
from game.balancers import DESIGNS, measure
from game.world import World


@pytest.fixture(scope="module")
def field(_world):
    w = World(_world.rcon, width=balancers.RIG_SIZE[0], height=balancers.RIG_SIZE[1])
    yield w
    w.reset()


def scores(r):
    return r.throughput, r.even_inputs, r.even_outputs


@pytest.mark.parametrize("name", [n for n in DESIGNS if n not in ("plain belt", "3 to 1 simple")])
def test_all_belts_open_share_evenly(field, name):
    design = DESIGNS[name]
    r = measure(field, design, ["full"] * len(design.inputs), lanes=False)
    assert min(scores(r)) > 0.98


# The score of each, to within 2%: also what a design can not do.
@pytest.mark.parametrize("name, supplies, kinds, expected", [
    ("4 to 4", "full full empty empty", "open open blocked blocked", (0.5, 1, 1)),
    ("4 to 4 full", "full full empty empty", "open open blocked blocked", (1, 1, 1)),
    ("3 to 1 simple", "full full full", "open", (1, 5 / 6, 1)),
    ("3 to 1 loop", "empty empty full", "open", (0.5, 1, 1)),
    ("3 to 1", "empty empty full", "open", (1, 1, 1)),
    ("1 to 3 loop", "full", "blocked blocked open", (0.5, 1, 1)),
    ("1 to 3", "full", "blocked blocked open", (1, 1, 1)),
    ("1 to 3", "full", "open blocked open", (1, 1, 5 / 6)),
    ("2 to 3 loop", "full full", "open open blocked", (0.75, 1, 1)),
    ("2 to 3", "full full", "open open blocked", (1, 1, 1)),
])
def test_blocked_and_empty_belts(field, name, supplies, kinds, expected):
    r = measure(field, DESIGNS[name], supplies.split(), kinds.split(), lanes=False)
    assert scores(r) == pytest.approx(expected, abs=0.02)


@pytest.mark.parametrize("supply", ["left", "right"])
def test_lane_balancer_fills_both_lanes(field, supply):
    [plain] = measure(field, DESIGNS["plain belt"], [supply]).lanes
    assert min(plain.values()) == 0
    [lanes] = measure(field, DESIGNS["lanes"], [supply]).lanes
    assert lanes["left"] == pytest.approx(rig.FULL_LANE / 2, rel=0.03)
    assert lanes["right"] == pytest.approx(rig.FULL_LANE / 2, rel=0.03)


def test_the_rig_can_block_one_lane(field):
    totals = {(s, k): measure(field, DESIGNS["plain belt"], [s], [f"{k} lane blocked"], lanes=False).total
              for s in ("left", "right") for k in ("left", "right")}
    # The names say which lane of the output is shut.
    assert totals["left", "left"] == totals["right", "right"] == 0
    assert totals["left", "right"] == pytest.approx(rig.FULL_LANE, rel=0.02)
    assert totals["right", "left"] == pytest.approx(rig.FULL_LANE, rel=0.02)


@pytest.mark.parametrize("name", balancers.LOOPS)
def test_a_loop_starts_again_after_a_blockade(field, name):
    design = DESIGNS[name]
    r = measure(field, design, ["full"] * len(design.inputs), jam=5 * rig.MINUTE, warm_up=5 * rig.MINUTE, lanes=False)
    assert min(scores(r)) > 0.98


def test_nothing_between_input_and_output_gives_nothing(field):
    """The judge itself: a gap in the belts must score zero."""
    field.reset()
    r = balancers.measure_built(field, [(22, 11)], [(22, 14)], ["full"])
    assert scores(r) == (0, 0, 0)
