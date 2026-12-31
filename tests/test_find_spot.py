"""Finding a spot on a drawn map. Does not need Factorio."""

from game.chains import find_spot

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
