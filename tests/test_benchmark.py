"""The layout and the waiting rule of the benchmark, without a server."""

from game.benchmark import CELL_H, CELL_W, COLUMNS, MAX_CHAINS, paced_wait, spots
from game.chains import layout


def test_chains_do_not_touch_each_other():
    tiles = [(x + dx, y + dy) for x, y in spots(MAX_CHAINS)
             for part in layout(furnace=True) for dx, dy in part.tiles()]
    assert len(set(tiles)) == len(tiles)


def test_all_chains_fit_in_the_columns():
    assert all(x + 6 <= CELL_W * COLUMNS for x, _ in spots(MAX_CHAINS))
    assert len({y for _, y in spots(MAX_CHAINS)}) * CELL_H >= MAX_CHAINS / COLUMNS * CELL_H


def test_waiting_never_overshoots():
    # At speed 1000 at most 60000 ticks per second can pass.
    assert paced_wait(6000, 1000) == 0.1
    assert paced_wait(60, 1) == 1
    assert paced_wait(1, 1000) == 0.001
