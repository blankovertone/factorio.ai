"""Finding a spot on a drawn map. Does not need Factorio."""

import pytest

from game import chains
from game.chains import layout

PLATES = layout(furnace=True)  # 6 wide, 2 high


def find_spot(ground, ore, amounts, parts=PLATES, kind="i"):
    return chains.find_spot(ground, ore, amounts, parts, kind)


FREE = ["." * 8] * 3
EQUAL = {(x, y): 100 for x in range(8) for y in range(3)}


def test_finds_the_only_spot():
    assert find_spot(FREE, ["........", ".ii.....", ".ii....."], EQUAL) == (1, 1)


def test_richest_ore_wins_from_nearest():
    """Drills at the poor edge of the ore stopped within 20 minutes."""
    ground = ["." * 14] * 3
    ore = ["..............", "ii...ii.......", "ii...ii......."]
    rich = {(x, y): 1000 for x in (0, 1) for y in (1, 2)}
    poor = {(x, y): 50 for x in (5, 6) for y in (1, 2)}
    assert find_spot(ground, ore, rich | poor) == (0, 1)


def test_nearest_wins_when_equally_rich():
    ground = ["." * 14] * 3
    ore = ["..............", "ii...ii.......", "ii...ii......."]
    same = {(x, y): 50 for x in (0, 1, 5, 6) for y in (1, 2)}
    assert find_spot(ground, ore, same) == (5, 1)


def test_all_four_tiles_count_not_only_the_best():
    ground = ["." * 14] * 3
    ore = ["..............", "ii...ii.......", "ii...ii......."]
    peak = {(5, 1): 900, (6, 1): 1, (5, 2): 1, (6, 2): 1}
    even = {(x, y): 400 for x in (0, 1) for y in (1, 2)}
    assert find_spot(ground, ore, peak | even) == (0, 1)


def test_drill_must_be_entirely_on_ore():
    assert find_spot(FREE, ["........", ".ii.....", ".i......"], EQUAL) is None


def test_other_ore_does_not_count():
    assert find_spot(FREE, ["........", ".cc.....", ".cc....."], EQUAL) is None


def test_obstacle_where_the_chest_goes():
    ground = ["........", "......T.", "........"]
    assert find_spot(ground, ["........", ".ii.....", ".ii....."], EQUAL) is None


def test_chain_stays_inside_the_area():
    assert find_spot(FREE, ["........", "....ii..", "....ii.."], EQUAL) is None


# --- every chain has its own shape ------------------------------------------------

def test_layout_of_the_plate_chain():
    assert [(p.name, p.x, p.y) for p in PLATES] == [
        ("burner-mining-drill", 0, 0), ("stone-furnace", 2, 0), ("burner-inserter", 4, 0), ("wooden-chest", 5, 0)]


@pytest.mark.parametrize("belt", [2, 3, 4, 9])
@pytest.mark.parametrize("corner", [False, True])
@pytest.mark.parametrize("furnace", [False, True])
def test_parts_never_overlap_and_the_belt_has_the_asked_length(belt, corner, furnace):
    parts = layout(belt, corner, furnace)
    tiles = [tile for part in parts for tile in part.tiles()]
    assert len(set(tiles)) == len(tiles)
    belts = [p for p in parts if p.name == "transport-belt"]
    assert len(belts) == belt
    assert len({p.direction for p in belts}) == (2 if corner else 1)


def test_corner_needs_two_belts():
    with pytest.raises(ValueError, match="at least 2"):
        layout(belt=1, corner=True)


def drawing(parts, w=14, h=10):
    """A map on which exactly this chain fits, with its drill at (1, 1)."""
    free = {(1 + x, 1 + y) for part in parts for x, y in part.tiles()}
    ground = ["".join("." if (x, y) in free else "T" for x in range(w)) for y in range(h)]
    ore = ["".join("i" if x in (1, 2) and y in (1, 2) else "." for x in range(w)) for y in range(h)]
    return ground, ore, {(x, y): 100 for x in range(w) for y in range(h)}


SHAPES = [layout(), layout(4), layout(4, corner=True), PLATES, layout(4, furnace=True), layout(4, True, True)]


@pytest.mark.parametrize("shape", range(len(SHAPES)))
def test_each_chain_only_needs_its_own_tiles(shape):
    ground, ore, amounts = drawing(SHAPES[shape])
    assert find_spot(ground, ore, amounts, SHAPES[shape]) == (1, 1)
    for x, y in (tile for part in SHAPES[shape] for tile in part.tiles()):
        blocked = list(ground)
        blocked[1 + y] = blocked[1 + y][:1 + x] + "T" + blocked[1 + y][2 + x:]
        assert find_spot(blocked, ore, amounts, SHAPES[shape]) is None


def test_mixed_ore_is_avoided():
    """A drill on two kinds delivers both, however rich that spot is."""
    ground = ["." * 14] * 3
    ore = ["..............", "ic...ii.......", "ii...ii......."]
    rich = {(x, y): 9000 for x in (0, 1) for y in (1, 2)}
    poor = {(x, y): 50 for x in (5, 6) for y in (1, 2)}
    assert find_spot(ground, ore, rich | poor) == (5, 1)


def test_finds_the_asked_ore():
    ground = ["." * 14] * 3
    ore = ["..............", "ii...cc.......", "ii...cc......."]
    amounts = {(x, y): 50 for x in (0, 1, 5, 6) for y in (1, 2)}
    assert find_spot(ground, ore, amounts, kind="c") == (5, 1)
