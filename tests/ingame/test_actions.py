"""Every build action works as asked or says exactly why it did not."""

import pytest

from game import chains
from game.world import EAST, NORTH, SOUTH, WEST, GameError, Ore

DIRECTIONS = [NORTH, EAST, SOUTH, WEST]


@pytest.fixture
def obstacle(w, lua):
    """Puts one thing from nature on tile (x, y)."""
    def put(name, x, y):
        position = f"{{{w.x0 + x} + 0.5, {w.y0 + y} + 0.5}}"
        if name == "water":
            lua(w, f"s.set_tiles{{{{name = 'water', position = {{{w.x0 + x}, {w.y0 + y}}}}}}}")
        else:
            lua(w, f"s.create_entity{{name = '{name}', position = {position}}}")
    return put


# --- why placing fails ----------------------------------------------------------

@pytest.mark.parametrize("name, reason", [
    ("water", "water"), ("tree-01", "tree"), ("rock-big", "rock"), ("cliff", "cliff"),
])
def test_reason_names_the_obstacle(w, obstacle, name, reason):
    obstacle(name, 10, 10)
    assert w.place("stone-furnace", 9, 9).reason == reason
    assert w.state() == []


def test_someone_standing_in_the_way(w, lua, obstacle):
    obstacle("character", 10, 10)
    reason = w.place("wooden-chest", 10, 10).reason
    lua(w, "for _, e in pairs(s.find_entities_filtered{name = 'character'}) do e.destroy() end")
    assert reason == "blocked"


@pytest.mark.parametrize("name", ["iron-ore", "small-biter", "tree-01", "item-on-ground", "character",
                                  "entity-ghost", "car", "cliff"])
def test_only_buildings_can_be_placed(w, name):
    assert w.place(name, 10, 10).reason == "not a building"
    assert w.state() == [] and w.terrain()[0][10][10] == "."


@pytest.mark.parametrize("ore, drill", [
    ("iron-ore", "pumpjack"), ("crude-oil", "burner-mining-drill"),
    ("uranium-ore", "burner-mining-drill"),  # needs acid, which this drill cannot take
])
def test_wrong_ore(w, ore, drill):
    w.reset([Ore(ore, 10, 10, 3, 3)])
    assert w.place(drill, 10, 10).reason == "wrong ore"


def test_electric_drill_accepts_uranium(w):
    w.reset([Ore("uranium-ore", 10, 10, 3, 3)])
    assert w.place("electric-mining-drill", 10, 10).ok


@pytest.mark.parametrize("direction", [1, 8, -2, 2.0, "east", None])
def test_invalid_direction(w, direction):
    assert w.place("burner-inserter", 5, 5, direction).reason == "invalid direction"
    assert w.state() == []


@pytest.mark.parametrize("x, y", [(5.5, 5), (5, 5.0), ("5", 5), (None, 5)])
def test_invalid_position(w, x, y):
    for r in (w.place("wooden-chest", x, y), w.insert(x, y, "coal", 1), w.remove(x, y)):
        assert (r.ok, r.reason) == (False, "invalid position")


def test_offshore_pump_needs_a_shore(w):
    assert w.place("offshore-pump", 5, 5).reason == "not on a shore"


def test_pumpjack_has_no_output_tile(w):
    w.reset([Ore("crude-oil", 11, 11, 1, 1, 300_000)])
    r = w.place("pumpjack", 10, 10)
    assert (r.ok, r.output) == (True, None)


# --- insert and remove ------------------------------------------------------------

@pytest.mark.parametrize("x, y", [(-1, 5), (32, 5), (5, -1), (5, 32)])
def test_nothing_outside_the_area_can_be_touched(w, lua, x, y):
    lua(w, f"s.create_entity{{name = 'wooden-chest', position = {{{w.x0 + x} + 0.5, {w.y0 + y} + 0.5}}, force = 'player'}}")
    try:
        assert w.insert(x, y, "coal", 1).reason == "outside the area"
        assert w.remove(x, y).reason == "outside the area"
    finally:
        count = lua(w, "local c = s.find_entities_filtered{name = 'wooden-chest'} rcon.print(#c) for _, e in pairs(c) do e.destroy() end")
    assert count == "1"


@pytest.mark.parametrize("count", [0, -1, 1.5, "1", None, 10**12])
def test_invalid_count(w, count):
    w.place("wooden-chest", 5, 5)
    r = w.insert(5, 5, "coal", count)
    assert (r.ok, r.reason) == (False, "invalid count")
    assert w.at(5, 5)["contents"] == {}


def test_partial_insert_is_visible(w):
    w.place("stone-furnace", 5, 5)
    r = w.insert(5, 5, "coal", 70)
    assert (r.ok, r.count, r.reason) == (True, 50, "full")
    r = w.insert(5, 5, "coal", 1)
    assert (r.ok, r.count, r.reason) == (False, None, "full")


def test_complete_insert_has_no_reason(w):
    w.place("stone-furnace", 5, 5)
    assert w.insert(5, 5, "coal", 50).reason is None


@pytest.mark.parametrize("name, item", [
    ("stone-furnace", "wooden-chest"), ("stone-furnace", "iron-gear-wheel"), ("burner-inserter", "iron-plate"),
    ("assembling-machine-1", "iron-plate"), ("transport-belt", "iron-plate"),
])
def test_not_accepted(w, name, item):
    w.place(name, 5, 5)
    assert w.insert(5, 5, item, 1).reason == "not accepted"


def test_full(w):
    w.place("wooden-chest", 5, 5)
    assert w.insert(5, 5, "coal", 10_000).count == 16 * 50
    assert w.insert(5, 5, "iron-plate", 1).reason == "full"
    w.place("stone-furnace", 8, 8)
    w.insert(8, 8, "coal", 50)
    assert w.insert(8, 8, "wood", 1).reason == "full"  # also fuel, but the slot is taken


def test_chain_refuses_a_partial_insert(w, monkeypatch):
    monkeypatch.setattr(chains, "COAL", 70)
    w.reset([Ore("iron-ore", 2, 3, 6, 4)])
    with pytest.raises(GameError, match="50 of 70"):
        chains.drill_chest(w, 4, 4)


# --- underground belts --------------------------------------------------------------

@pytest.mark.parametrize("direction, step", [(NORTH, (0, -1)), (EAST, (1, 0)), (SOUTH, (0, 1)), (WEST, (-1, 0))])
def test_ore_travels_through_an_underground_belt(w, direction, step):
    def tile(i):
        return x + i * step[0], y + i * step[1]
    w.reset([Ore("iron-ore", 15, 15, 2, 2)])
    x, y = w.place("burner-mining-drill", 15, 15, direction).output
    w.insert(15, 15, "coal", 5)
    assert w.place("underground-belt", *tile(0), direction, underground="entrance").ok
    assert w.place("underground-belt", *tile(4), direction, underground="exit").ok
    assert w.place("burner-inserter", *tile(5), direction).ok
    w.insert(*tile(5), "coal", 1)
    assert w.place("wooden-chest", *tile(6)).ok
    w.run(1200)
    assert w.at(*tile(6))["contents"].get("iron-ore", 0) >= 2
    assert [w.at(*tile(i))["underground"] for i in (0, 4)] == ["entrance", "exit"]
    assert [w.at(*tile(i))["direction"] for i in (0, 4)] == [direction] * 2


def test_underground_end_must_make_sense(w):
    assert w.place("underground-belt", 5, 5, EAST).ok
    assert w.at(5, 5)["underground"] == "entrance"
    assert w.place("underground-belt", 8, 5, EAST, underground="sideways").reason == "invalid underground end"
    assert w.place("transport-belt", 9, 5, EAST, underground="exit").reason == "invalid underground end"


# --- rectangular buildings ------------------------------------------------------------

@pytest.mark.parametrize("name, long, short", [("boiler", 3, 2), ("splitter", 2, 1)])
@pytest.mark.parametrize("direction", DIRECTIONS)
def test_rectangular_building_covers_exactly_its_tiles(w, name, long, short, direction):
    width, height = (long, short) if direction in (NORTH, SOUTH) else (short, long)
    assert w.place(name, 10, 10, direction).ok
    e = w.at(10, 10)
    assert (e["x"], e["y"], e["w"], e["h"], e["direction"]) == (10, 10, width, height, direction)
    ground = w.terrain()[0]
    covered = {(x, y) for y in range(32) for x in range(32) if ground[y][x] == "#"}
    assert covered == {(10 + dx, 10 + dy) for dx in range(width) for dy in range(height)}
    # Exactly fits in the corner, and not one tile further.
    assert w.place(name, 32 - width, 32 - height, direction).ok
    assert w.place(name, 33 - width, 0, direction).reason == "outside the area"
    assert w.place(name, 0, 33 - height, direction).reason == "outside the area"
    # Right next to it is free, the last covered tile is not.
    assert w.place("wooden-chest", 9 + width, 9 + height).reason == "occupied"
    assert w.place("wooden-chest", 10 + width, 10).ok
    assert w.place("wooden-chest", 10, 10 + height).ok


# --- emptying a chest -----------------------------------------------------------------

def test_empty_chest_keeps_the_chest(w):
    w.place("wooden-chest", 5, 5)
    w.insert(5, 5, "coal", 60)
    w.insert(5, 5, "iron-plate", 5)
    r = w.empty_chest(5, 5)
    assert (r.ok, r.count) == (True, 65)
    assert (w.at(5, 5)["name"], w.at(5, 5)["contents"]) == ("wooden-chest", {})
    assert w.ground_items() == []
    r = w.empty_chest(5, 5)
    assert (r.ok, r.reason, r.count) == (False, "nothing in it", None)


def test_only_a_chest_can_be_emptied(w):
    w.place("stone-furnace", 5, 5)
    w.insert(5, 5, "coal", 5)
    assert w.empty_chest(5, 5).reason == "no chest"
    assert w.at(5, 5)["contents"] == {"coal": 5}
    assert w.empty_chest(9, 9).reason == "no chest"
    assert w.empty_chest(32, 0).reason == "outside the area"
    assert w.empty_chest(5.0, 5).reason == "invalid position"


def test_chain_continues_after_emptying_a_full_chest(w):
    """The reason this action exists: a full chest stops everything before it."""
    w.reset([Ore("iron-ore", 2, 3, 6, 4)])
    chest = chains.drill_belt_chest(w, 4, 4)
    w.insert(*chest, "wood", 16 * 100)
    w.run(1200)
    assert "iron-ore" not in w.at(*chest)["contents"]
    assert w.empty_chest(*chest).count == 1600
    w.run(600)
    assert w.at(*chest)["contents"].get("iron-ore", 0) > 0
