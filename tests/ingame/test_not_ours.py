"""A building of somebody else: in the way, and it stays."""

import pytest

from game.world import EAST

COVERED = {(x, y) for x in (10, 11, 12) for y in (10, 11, 12)}


def test_it_blocks_its_tiles_and_is_none_of_our_buildings(w, lua):
    empty = w.terrain()
    assert w.add_obstacle("assembler", 10, 10).ok
    tiles = w.tiles()
    blocked = {(x, y) for y in range(32) for x in range(32) if tiles["blocked"][y][x] == "1"}
    shown = {(x, y) for y in range(32) for x in range(32) if tiles["ground"][y][x] == "B"}
    assert blocked == shown == COVERED and w.state() == []
    w.reset()
    assert w.terrain() == empty
    assert lua(w, "rcon.print(s.count_entities_filtered{name = 'assembling-machine-1'})") == "0"


def test_nobody_removes_it_or_builds_on_it(w):
    w.add_obstacle("assembler", 10, 10)
    before = w.tiles()
    for x, y in COVERED:
        assert w.remove(x, y).reason == "not yours"
        assert w.place("transport-belt", x, y, EAST).reason == "blocked"
        assert w.insert(x, y, "coal", 1).reason == "empty"
    assert w.remove(13, 10).reason == "empty"
    assert w.tiles() == before


def test_our_own_assembler_is_still_ours(w):
    assert w.place("assembling-machine-1", 10, 10).ok
    assert w.tiles()["blocked"][10][10] == "0" and w.tiles()["ground"][10][10] == "#"
    assert [e["name"] for e in w.state()] == ["assembling-machine-1"]
    assert w.remove(11, 11).ok


@pytest.mark.parametrize("x, y, reason", [(8, 8, "occupied"), (10, 10, "occupied"), (30, 0, "outside the area")])
def test_only_where_there_is_room(w, x, y, reason):
    w.place("wooden-chest", 10, 10)
    assert w.add_obstacle("assembler", x, y).reason == reason
    assert set("".join(w.terrain()[0])) == {".", "#"}


@pytest.mark.parametrize("between, arrives", [(3, True), (4, True), (5, False)])
def test_an_underground_belt_goes_below_it(w, between, arrives):
    w.place("underground-belt", 9, 11, EAST, "entrance")
    w.place("underground-belt", 10 + between, 11, EAST, "exit")
    w.add_obstacle("assembler", 10, 10)
    assert ([9, 11, 10 + between, 11] in [[*a, *b] for a, b in w.links()]) == arrives
