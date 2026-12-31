"""Finding a spot on a drawn map. Does not need Factorio."""

from game.chains import find_spot

FREE = ["." * 8] * 3


def test_finds_the_only_spot():
    assert find_spot(FREE, ["........", ".ii.....", ".ii....."]) == (1, 1)


def test_drill_must_be_entirely_on_ore():
    assert find_spot(FREE, ["........", ".ii.....", ".i......"]) is None


def test_other_ore_does_not_count():
    assert find_spot(FREE, ["........", ".cc.....", ".cc....."]) is None


def test_obstacle_where_the_chest_goes():
    ground = ["........", "......T.", "........"]
    assert find_spot(ground, ["........", ".ii.....", ".ii....."]) is None


def test_chain_stays_inside_the_area():
    assert find_spot(FREE, ["........", "....ii..", "....ii.."]) is None
