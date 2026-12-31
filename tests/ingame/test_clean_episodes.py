"""Every episode starts from exactly the same situation, whatever came before."""

import time

import pytest

from game import chains, watch
from game.world import EAST, GameError, Ore, World

IRON = [Ore("iron-ore", 2, 3, 6, 4)]


@pytest.fixture
def snapshot(lua):
    """Everything in and just around the area: tiles, entities, exact ore
    amounts, items on the ground and pollution."""
    def take(w, margin=5):
        a = w.area
        box = (f"{{{{{a['x'] - margin}, {a['y'] - margin}}}, "
               f"{{{a['x'] + a['w'] + margin}, {a['y'] + a['h'] + margin}}}}}")
        text = lua(w, f"""
            local lines = {{'pollution ' .. s.get_total_pollution()}}
            for _, e in pairs(s.find_entities_filtered{{area = {box}}}) do
              lines[#lines + 1] = table.concat({{e.name, e.position.x, e.position.y, e.force.name,
                e.type == 'resource' and e.amount or '', e.type == 'tree' and e.tree_stage_index .. '/' .. e.tree_color_index .. '/' .. e.tree_gray_stage_index or '',
                e.type == 'cliff' and e.cliff_orientation or '', e.graphics_variation or ''}}, ' ')
            end
            for _, t in pairs(s.find_tiles_filtered{{area = {box}}}) do
              lines[#lines + 1] = t.name .. ' ' .. t.position.x .. ' ' .. t.position.y
            end
            rcon.print(table.concat(lines, '|'))""")
        return sorted(text.split("|"))
    return take


def ticks_in(w, seconds):
    before = w.tick()
    time.sleep(seconds)
    return w.tick() - before


# --- time ---------------------------------------------------------------------

@pytest.mark.parametrize("wipe", [World.reset, World.clear])
def test_interrupted_run_does_not_continue_after_wiping(w, wipe):
    # The same as a run() whose connection drops right after the start.
    w._lua("run_ticks", ticks=1_000_000, speed=1)
    wipe(w)
    assert ticks_in(w, 0.2) == 0


def test_time_stands_still_after_connecting(w):
    w.resume()
    World(w.rcon)
    assert ticks_in(w, 0.2) == 0


def test_time_stands_still_after_opening_a_map(w):
    w.resume()
    World.map(w.rcon, 3)
    assert ticks_in(w, 0.2) == 0


def test_viewer_moves_between_maps_without_stopping_or_wiping_them(w):
    m = World.map(w.rcon, 3)
    chest = chains.build_on_map(m)
    w.resume()
    watch.go(w.rcon, 3)
    assert ticks_in(w, 0.2) > 0
    assert m.at(*chest)
    watch.go(w.rcon, 0)
    assert ticks_in(w, 0.2) > 0


# --- real maps ----------------------------------------------------------------

def play(m):
    """Leaves mined ore, an item on the ground, pollution and a chain behind."""
    x, y = chains.spot_on_map(m, chains.layout())
    drill = m.place("burner-mining-drill", x, y, EAST)
    m.insert(x, y, "coal", 5)
    m.run(600)
    return drill


AGAIN = pytest.mark.parametrize("again", [
    lambda m: m.clear() or m,
    lambda m: World.map(m.rcon, 5),
], ids=["clear", "map"])


@AGAIN
def test_used_map_equals_a_fresh_one(w, snapshot, again):
    m = World.map(w.rcon, 5)
    fresh = snapshot(m)
    assert play(m).ok
    assert snapshot(m) != fresh
    assert snapshot(again(m)) == fresh


@AGAIN
def test_removed_trees_and_rocks_come_back(w, lua, snapshot, again):
    m = World.map(w.rcon, 5)
    fresh = snapshot(m)
    ground = m.terrain()[0]
    removed = sum(m.remove(x, y).ok for y in range(64) for x in range(64) if ground[y][x] == "T")
    # Pollution takes leaves and colour; it takes hours, so do it by hand.
    lua(m, f"for _, e in pairs(s.find_entities_filtered{{type = 'tree', area = {{{{{m.x0}, {m.y0}}}, "
           f"{{{m.x0 + 64}, {m.y0 + 64}}}}}}}) do e.tree_stage_index = 3 e.tree_gray_stage_index = 2 end")
    used = snapshot(m)
    assert removed > 400 and len(used) == len(fresh) - removed
    assert snapshot(again(m)) == fresh


def test_removed_rocks_come_back(w, snapshot):
    m = World.map(w.rcon, 2)
    fresh = snapshot(m)
    rocks = [line for line in fresh if line.startswith("rock-")]
    assert len(rocks) >= 8
    for line in rocks:
        _, x, y, *_ = line.split()
        m.remove(int(float(x)) - m.x0, int(float(y)) - m.y0)
    assert len([line for line in snapshot(m) if line.startswith("rock-")]) < len(rocks)
    m.clear()
    assert snapshot(m) == fresh


@pytest.mark.parametrize("number", [5, 9])
def test_map_does_not_depend_on_what_the_server_did_before(w, lua, snapshot, number):
    """The game throws dice for trees that ore lands on; the dice go on rolling
    between two maps, so generating the same map again gave other trees. Only
    which picture is drawn (the last column) still differs: nothing else in the
    game depends on it."""
    seen = set()
    for _ in range(4):
        m = World.map(w.rcon, number, size=60)  # a size no other test uses
        seen.add("|".join(line.rsplit(" ", 1)[0] if " neutral " in line else line for line in snapshot(m)))
        lua(m, "game.delete_surface(s) game.delete_surface(s.name .. '-original')")
        w.run(2)  # a surface disappears at the end of the tick
    assert len(seen) == 1


def test_restored_map_equals_what_factorio_generated(w, snapshot):
    """Several times: new ore used to remove a few random trees every time."""
    m = World.map(w.rcon, 5, size=56, as_is=True)  # a size no other test uses
    generated = snapshot(m)
    for _ in range(5):
        m.clear()
        assert snapshot(m) == generated


def test_ore_outside_the_edge_is_restored(w, lua, snapshot):
    """A drill at the edge also mines outside the area, and can drop there."""
    m = World.map(w.rcon, 3)
    fresh = snapshot(m)
    x, y = m.x0 + 64, m.y0 + 64
    lua(m, f"for _, e in pairs(s.find_entities_filtered{{type = 'resource', area = {{{{{m.x0 - 3}, {m.y0 - 3}}}, "
           f"{{{x + 3}, {y + 3}}}}}}}) do e.amount = 1 end "
           f"s.create_entity{{name = 'item-on-ground', position = {{{x + 2}, {y + 2}}}, stack = 'coal'}}")
    assert snapshot(m) != fresh
    m.clear()
    assert snapshot(m) == fresh


def test_map_stays_in_place_when_the_nearest_ore_is_used_up(w, lua):
    m = World.map(w.rcon, 3)
    before = (m.x0, m.y0, m.terrain())
    lua(m, f"for _, e in pairs(s.find_entities_filtered{{type = 'resource', position = "
           f"{{{m.x0 + 32}, {m.y0 + 32}}}, radius = 6}}) do e.destroy() end")
    m = World.map(w.rcon, 3)
    assert (m.x0, m.y0, m.terrain()) == before


def test_map_in_another_size_is_fresh_too(w, snapshot):
    small = World.map(w.rcon, 5, size=48)
    fresh = snapshot(small)
    assert play(World.map(w.rcon, 5)).ok
    assert snapshot(World.map(w.rcon, 5, size=48)) == fresh


def test_every_resource_is_fresh_after_building_on_the_others(w, snapshot):
    """The areas around iron and coal overlap on map 4: they are 6 tiles apart."""
    kinds = ["iron-ore", "copper-ore", "coal", "stone"]
    fresh = [snapshot(World.map(w.rcon, 4, resource=kind)) for kind in kinds]
    for kind in kinds:
        m = World.map(w.rcon, 4, resource=kind)
        chains.build_on_map(m, kind)
        m.run(600)
    assert [snapshot(World.map(w.rcon, 4, resource=kind)) for kind in kinds] == fresh


def test_clear_leaves_a_player_alone(w, lua):
    m = World.map(w.rcon, 3)
    x, y = chains.spot_on_map(m, chains.layout())
    lua(m, f"s.create_entity{{name = 'character', position = {{{m.x0 + x}, {m.y0 + y}}}, force = 'player'}}")
    m.clear()
    count = lua(m, "local c = s.find_entities_filtered{name = 'character'} rcon.print(#c) for _, e in pairs(c) do e.destroy() end")
    assert count == "1"


def test_same_actions_same_result_on_a_real_map(w):
    outcomes = set()
    m = World.map(w.rcon, 5)
    spot = chains.spot_on_map(m, chains.layout(belt=4))
    for _ in range(4):
        m.clear()
        chains.drill_belt_chest(m, *spot)
        m.run(900)
        outcomes.add(repr(m.state()))
    assert len(outcomes) == 1


# --- grass field --------------------------------------------------------------

def test_reset_removes_items_just_outside_and_pollution(w, lua):
    left_behind = "rcon.print(s.count_entities_filtered{type = 'item-entity'} .. ' ' .. s.get_total_pollution())"
    w.reset([Ore("iron-ore", 28, 8, 4, 4)])
    assert w.place("burner-mining-drill", 30, 9, EAST).output == (32, 9)
    w.insert(30, 9, "coal", 5)
    w.run(400)
    items, pollution = lua(w, left_behind).split()
    assert int(items) > 0 and float(pollution) > 0
    w.reset()
    assert lua(w, left_behind) == "0 0"


@pytest.mark.parametrize("bad, reason", [
    (Ore("iron-ore", 31, 0, 6, 6), "outside the area"),
    (Ore("does-not-exist", 0, 0, 1, 1), "unknown ore"),
    (Ore("wooden-chest", 0, 0, 1, 1), "unknown ore"),
    (Ore("iron-ore", 0, 0, 1, 1, amount=0), "invalid ore"),
    (Ore("iron-ore", 0.5, 0, 1, 1), "invalid ore"),
    (Ore("iron-ore", 0, 0, 0, 1), "invalid ore"),
])
def test_bad_ore_list_changes_nothing(w, bad, reason):
    w.reset(IRON)
    w.place("wooden-chest", 20, 20)
    before = w.state(), w.terrain()
    with pytest.raises(GameError, match=reason):
        w.reset([Ore("copper-ore", 0, 0, 2, 2), bad])
    assert (w.state(), w.terrain()) == before
