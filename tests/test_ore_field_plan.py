"""The drawings of ore fields, without a server."""

from itertools import chain

import pytest

from game.ore_field import BURNER, FILL_A_LANE, LAYOUTS, add_chests, plan
from game.world import SOUTH, WEST

STEP = {SOUTH: (0, 1), WEST: (-1, 0)}
SIZES = [(1, 1), (2, 2), (5, 5), (10, 10), (11, 3), (30, 30), (33, 31), (13, 64)]


def tiles(p):
    return list(chain.from_iterable(
        [(q.x, q.y), (q.x + 1, q.y)] if q.name == "splitter" else q.tiles() for q in p.parts))


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("width, height", SIZES)
def test_nothing_overlaps(layout, width, height):
    p = plan(layout, width, height)
    if layout != "one side":
        add_chests(p, 5)
    assert len(tiles(p)) == len(set(tiles(p)))
    assert p.drills() and p.ends


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("width, height", SIZES)
def test_every_drill_reaches_ore(layout, width, height):
    p = plan(layout, width, height)
    for d in p.drills():
        alone = type(p)(width, height, [d])
        assert alone.reached()


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("width, height", SIZES)
def test_every_belt_goes_on_until_it_leaves_the_field(layout, width, height):
    p = plan(layout, width, height)
    belts = {(q.x, q.y): STEP[q.direction] for q in p.parts if q.name == "transport-belt"}
    for q in p.parts:
        if q.name == "splitter":  # what leaves on the right half has nowhere to go
            belts |= {(q.x, q.y): (0, 1), (q.x + 1, q.y): (-1, 1)}
    for x, y in belts:
        for _ in range(len(belts)):
            if (x, y) in p.ends:
                break
            dx, dy = belts[x, y]
            x, y = x + dx, y + dy
            assert (x, y) in belts
        assert (x, y) in p.ends


@pytest.mark.parametrize("width, height", SIZES)
def test_electric_reaches_everything_and_burner_all_but_the_belts(width, height):
    for layout in ("electric dense", "electric wide"):
        assert len(plan(layout, width, height).reached()) == width * height
    p = plan("both sides", width, height)
    belts = {(q.x, q.y) for q in p.parts if q.name == "transport-belt"}
    missed = {(x, y) for x in range(width) for y in range(height)} - p.reached()
    assert missed == {(x, y) for x, y in belts if x < width and y < height}


@pytest.mark.parametrize("width, height, belts", [(30, 30, 3), (30, 60, 6), (30, 20, 2), (30, 10, 1), (25, 30, 3)])
def test_merged_lines_fit_on_the_belts_that_leave(width, height, belts):
    p = plan("merged", width, height)
    assert len(p.ends) == belts
    per_side = sum(d.name == BURNER for d in p.drills()) / 2 / belts
    assert per_side <= FILL_A_LANE[BURNER]


def test_chests_need_room_between_the_belts():
    with pytest.raises(ValueError, match="too close"):
        add_chests(plan("one side", 10, 10), 5)


def test_wrong_input_is_refused():
    with pytest.raises(ValueError):
        plan("spiral", 10, 10)
    with pytest.raises(ValueError):
        plan("merged", 0, 10)
