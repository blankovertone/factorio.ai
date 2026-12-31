"""The arithmetic of the balancers, without a server."""

import pytest

from game import balancers
from game.balancers import Outcome, fair_shares


@pytest.mark.parametrize("limits, total, shares", [
    ([900, 900, 900], 900, [300, 300, 300]),
    ([900, 450, 0], 1350, [900, 450, 0]),
    ([900, 100, 900], 900, [400, 100, 400]),
    ([0, 0], 0, [0, 0]),
])
def test_fair_shares(limits, total, shares):
    assert fair_shares(limits, total) == shares


def outcome(flow, supplied, room):
    return Outcome(flow, supplied, room, (None,) * len(room))


def test_scores():
    even = outcome(((300, 300, 300),), (900, 900, 900), (900,))
    assert (even.throughput, even.even_inputs, even.even_outputs) == (1, 1, 1)
    one_stands_still = outcome(((900,), (0,)), (900,), (900, 900))
    assert (one_stands_still.throughput, one_stands_still.even_outputs) == (1, 0.5)
    halved = outcome(((450, 0),), (900, 0), (900,))
    assert (halved.throughput, halved.even_inputs) == (0.5, 1)
    nothing = outcome(((0,),), (900,), (900,))
    assert (nothing.throughput, nothing.even_inputs, nothing.even_outputs) == (0, 0, 0)


def test_blocked_or_empty_belts_do_not_count_against_it():
    r = outcome(((900, 0), (0, 0)), (900, 0), (900, 0))
    assert (r.throughput, r.even_inputs, r.even_outputs) == (1, 1, 1)


def test_a_drawing_with_a_mistake_is_refused():
    for rows in (("S.",), ("x",)):
        with pytest.raises(ValueError):
            balancers.Design(rows, (0,), (0,)).parts()
