"""Trees, rocks, cliffs and water: what can be taken away, and what comes back."""

import pytest

from game import chains
from game.world import EAST, NORTH, GameError, Ore, World


@pytest.fixture
def rock(w, lua):
    lua(w, f"s.create_entity{{name = 'rock-big', position = {{{w.x0 + 10}, {w.y0 + 10}}}}}")


# --- take away ------------------------------------------------------------------

def test_tree_can_be_removed_and_leaves_room(w):
    assert w.add_obstacle("tree", 10, 10).ok
    assert w.place("wooden-chest", 10, 10).reason == "tree"
    assert w.remove(10, 10).ok
    assert w.remove(10, 10).reason == "empty"
    assert w.place("wooden-chest", 10, 10).ok


def test_rock_can_be_removed_from_every_tile_it_covers(w, rock):
    marked = [(x, y) for y in range(32) for x in range(32) if w.terrain()[0][y][x] == "T"]
    assert marked == [(9, 9), (10, 9), (9, 10), (10, 10)]
    assert w.remove(11, 10).reason == "empty"  # touches the rock, but is free
    assert w.remove(9, 9).ok
    assert "T" not in "".join(w.terrain()[0])


@pytest.mark.parametrize("kind", ["water", "cliff"])
def test_water_and_cliffs_stay(w, kind):
    assert w.add_obstacle(kind, 10, 10).ok
    before = w.terrain()
    assert w.remove(10, 10).reason == kind
    assert w.terrain() == before


def test_removing_a_building_leaves_ore_alone(w):
    w.reset([Ore("iron-ore", 5, 5, 2, 2)])
    assert w.remove(5, 5).reason == "empty"
    assert w.place("burner-mining-drill", 5, 5).ok and w.remove(5, 5).ok
    assert len(w.ores()) == 4


@pytest.mark.parametrize("number", [2, 3, 5])  # many trees, rocks and cliffs
def test_every_tile_of_a_map_does_what_the_terrain_shows(w, number):
    m = World.map(w.rcon, number)
    ground = m.terrain()[0]
    tiles = [(x, y) for y in range(0, 64, 3) for x in range(64)]
    for x, y in tiles:
        r = m.remove(x, y)
        if ground[y][x] == ".":
            assert r.reason == "empty", (x, y)
        elif not r.ok:  # a tree removed earlier may have covered this one too
            assert r.reason in ("cliff", "water", "empty"), (x, y)
    after = m.terrain()[0]
    for x, y in tiles:
        # Two trees can share a tile; a second time takes the other one.
        while after[y][x] == "T" and m.remove(x, y).ok:
            after = m.terrain()[0]
        assert after[y][x] != "T", (x, y)


# --- put in the way on purpose ----------------------------------------------------

@pytest.mark.parametrize("kind, direction, covered", [
    ("tree", NORTH, {(10, 10)}),
    ("water", NORTH, {(10, 10)}),
    ("cliff", NORTH, {(x, y) for x in (9, 10) for y in range(8, 13)}),
    ("cliff", EAST, {(x, y) for x in range(8, 12) for y in (9, 10, 11)}),
])
def test_obstacle_covers_these_tiles_and_reset_removes_it(w, lua, kind, direction, covered):
    empty = w.terrain()
    assert w.add_obstacle(kind, 10, 10, direction).ok
    ground = w.terrain()[0]
    assert {(x, y) for y in range(32) for x in range(32) if ground[y][x] != "."} == covered
    # A player sees whether it can be taken away; so must whoever reads this.
    assert {ground[y][x] for x, y in covered} == {{"tree": "T", "water": "~", "cliff": "C"}[kind]}
    assert w.place("transport-belt", 10, 10).reason == kind
    w.reset()
    assert w.terrain() == empty
    assert lua(w, f"rcon.print(s.count_entities_filtered{{area = {{{{{w.x0}, {w.y0}}}, {{{w.x0 + 32}, {w.y0 + 32}}}}}}})") == "0"


@pytest.mark.parametrize("kind", ["tree", "water", "cliff"])
def test_obstacle_only_where_there_is_room(w, kind):
    w.place("wooden-chest", 10, 10)
    assert w.add_obstacle(kind, 10, 10).reason == "occupied"
    assert w.add_obstacle(kind, 32, 0).reason == "outside the area"
    assert [e["name"] for e in w.state()] == ["wooden-chest"]
    assert set("".join(w.terrain()[0])) == {".", "#"}


def test_cliff_beside_its_grid_is_refused(w):
    assert w.add_obstacle("cliff", 11, 10).reason == "off the cliff grid"
    assert "C" not in "".join(w.terrain()[0])


def test_wrong_obstacle(w):
    assert w.add_obstacle("iron-ore", 10, 10).reason == "unknown"
    assert w.add_obstacle("cliff", 10, 10, 3).reason == "invalid direction"
    with pytest.raises(GameError, match="real map"):
        World.map(w.rcon, 1).add_obstacle("tree", 10, 10)


@pytest.mark.parametrize("kind", ["water", "cliff"])
def test_underground_belt_crosses_an_obstacle(w, kind):
    """What the first learning task asks for: water and cliffs can be crossed."""
    w.reset([Ore("iron-ore", 4, 10, 2, 2)])
    assert w.add_obstacle(kind, 10, 10).ok
    x, y = w.place("burner-mining-drill", 4, 10, EAST).output
    w.insert(4, 10, "coal", 5)
    ground = w.terrain()[0]
    while ground[y][x + 1] == ".":
        assert w.place("transport-belt", x, y, EAST).ok
        x += 1
    far = x + 1
    while ground[y][far] != ".":
        far += 1
    assert w.place("underground-belt", x, y, EAST, underground="entrance").ok
    assert w.place("underground-belt", far, y, EAST, underground="exit").ok
    w.run(1200)
    assert w.at(far, y)["contents"].get("iron-ore", 0) > 0


@pytest.mark.parametrize("tree_first", [True, False])
def test_a_tree_on_a_cliff_does_not_hide_it(w, lua, tree_first):
    """On real maps they share tiles. Without the tree it is still a cliff."""
    def tree(x, y):
        lua(w, f"s.create_entity{{name = 'tree-01', position = {{{w.x0 + x + 0.5}, {w.y0 + y + 0.5}}}}}")
    w.add_obstacle("cliff", 10, 10)
    covered = [(x, y) for y in range(32) for x in range(32) if w.terrain()[0][y][x] == "C"]
    if tree_first:
        w.reset()
    for t in covered:
        tree(*t)
    if tree_first:
        # The game itself would not put it there any more.
        lua(w, f"s.create_entity{{name = 'cliff', position = {{{w.x0 + 10}, {w.y0 + 10.5}}}, cliff_orientation = 'west-to-east'}}")
    tiles = w.tiles()
    cliffs = [(x, y) for y in range(32) for x in range(32) if tiles["ground"][y][x] == "C"]
    assert cliffs and all(tiles["blocked"][y][x] == "1" for x, y in cliffs)
    for x, y in covered:
        while w.remove(x, y).ok:
            pass
        fits = w.place("wooden-chest", x, y).ok
        assert fits == (tiles["blocked"][y][x] == "0"), (x, y)


def test_a_lake_or_cliff_beside_the_field_does_not_get_in_the_way(w, lua):
    """A server gets a random world. What lies just outside the field blocked a
    cliff of 4 tiles wide at its edge, but only on some servers."""
    right = w.x0 + w.area["w"]
    try:
        lua(w, f"""local s, t = game.surfaces.nauvis, {{}}
            for x = {right}, {right + 9} do for y = {w.y0}, {w.y0 + 31} do t[#t + 1] = {{name = 'water', position = {{x, y}}}} end end
            s.set_tiles(t)
            s.create_entity{{name = 'wooden-chest', position = {{{w.x0 - 2.5}, {w.y0 + 5.5}}}, force = 'player'}}""".replace("\n", " "))
        w.reset()
        assert w.add_obstacle("cliff", 30, 18, EAST).ok
        # Somebody else can build there: only nature goes.
        assert lua(w, f"rcon.print(game.surfaces.nauvis.count_entities_filtered{{name = 'wooden-chest', position = {{{w.x0 - 2.5}, {w.y0 + 5.5}}}}})") == "1"
    finally:
        lua(w, f"""local s, t = game.surfaces.nauvis, {{}}
            for x = {right}, {right + 9} do for y = {w.y0}, {w.y0 + 31} do t[#t + 1] = {{name = 'grass-1', position = {{x, y}}}} end end
            s.set_tiles(t)
            for _, e in pairs(s.find_entities_filtered{{name = 'wooden-chest', area = {{{{{w.x0 - 5}, {w.y0}}}, {{{w.x0}, {w.y0 + 32}}}}}}}) do e.destroy() end""".replace("\n", " "))
