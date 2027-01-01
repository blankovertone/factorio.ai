"""What we see is what is really there."""

import pytest

from game import chains
from game.world import EAST, Ore, World

IRON = [Ore("iron-ore", 2, 3, 6, 4)]


# --- state ------------------------------------------------------------------------

def test_belts_undergrounds_and_splitters_show_everything_on_them(w):
    """What the ore lost must be somewhere on the belts, while there is room."""
    w.reset(IRON)
    x, y = w.place("burner-mining-drill", 4, 4, EAST).output
    w.insert(4, 4, "coal", 20)
    w.place("transport-belt", x, y, EAST)
    w.place("underground-belt", x + 1, y, EAST, underground="entrance")
    w.place("underground-belt", x + 5, y, EAST, underground="exit")
    w.place("splitter", x + 6, y, EAST)
    start = sum(o["amount"] for o in w.ores())

    def on_belts():
        seen = {}
        for e in w.state():
            if e["name"] != "burner-mining-drill":
                n = e["contents"].get("iron-ore", 0)
                assert n == sum(lane.get("iron-ore", 0) for lane in e["lanes"].values())
                seen[e["name"]] = seen.get(e["name"], 0) + n
        return seen
    for _ in range(6):
        w.run(1000)
        assert sum(on_belts().values()) == start - sum(o["amount"] for o in w.ores())
    w.run(8000)
    assert min(on_belts().values()) > 0  # by now everything is backed up


def test_an_inserter_fills_the_far_lane(w):
    w.place("wooden-chest", 10, 10)
    w.insert(10, 10, "iron-plate", 3)
    w.place("burner-inserter", 11, 10, EAST)
    w.insert(11, 10, "coal", 1)
    w.place("transport-belt", 12, 10, 0)  # going north, so east is right
    w.run(400)
    assert w.at(12, 10)["lanes"] == {"left": {}, "right": {"iron-plate": 3}}


def test_furnace_shows_fuel_input_output_recipe_and_progress(w):
    w.place("stone-furnace", 5, 5)
    w.insert(5, 5, "coal", 3)
    w.insert(5, 5, "iron-ore", 5)
    w.run(300)  # one plate takes 3.2 seconds, 192 ticks
    e = w.at(5, 5)
    assert (e["fuel"], e["input"], e["output"]) == ({"coal": 2}, {"iron-ore": 3}, {"iron-plate": 1})
    assert e["contents"] == {"coal": 2, "iron-ore": 3, "iron-plate": 1}
    assert e["recipe"] == "iron-plate"
    assert 0.4 < e["progress"] < 0.7
    assert e["burning"]["item"] == "coal"
    assert 3_000_000 < e["burning"]["joules"] < 4_000_000  # coal holds 4 MJ


def test_machine_without_recipe_or_fuel(w):
    w.place("assembling-machine-1", 5, 5)
    e = w.at(5, 5)
    assert (e["input"], e["output"], e["contents"]) == ({}, {}, {})
    assert not {"recipe", "fuel", "burning", "fluids"} & set(e)


def test_drill_shows_fuel_but_no_input(w):
    w.reset(IRON)
    w.place("burner-mining-drill", 4, 4, EAST)
    w.insert(4, 4, "coal", 5)
    e = w.at(4, 4)
    assert e["fuel"] == {"coal": 5}
    assert not {"input", "output", "burning"} & set(e)


def test_fluids(w, lua):
    w.place("storage-tank", 5, 5)
    assert "fluids" not in w.at(5, 5)
    lua(w, "s.find_entities_filtered{name = 'storage-tank'}[1].insert_fluid{name = 'water', amount = 500}")
    assert w.at(5, 5)["fluids"] == {"water": 500}


# --- ore and items on the ground ------------------------------------------------------

def test_ore_amounts(w):
    w.reset([Ore("iron-ore", 2, 3, 2, 1, amount=700), Ore("coal", 31, 31, 1, 1, amount=5)])
    assert w.ores() == [
        {"name": "iron-ore", "x": 2, "y": 3, "amount": 700},
        {"name": "iron-ore", "x": 3, "y": 3, "amount": 700},
        {"name": "coal", "x": 31, "y": 31, "amount": 5},
    ]
    w.reset()
    assert w.ores() == []


def test_items_on_the_ground(w):
    assert w.ground_items() == []
    w.reset(IRON)
    x, y = w.place("burner-mining-drill", 4, 4, EAST).output
    w.insert(4, 4, "coal", 5)
    w.run(600)
    assert w.ground_items() == [{"name": "iron-ore", "x": x, "y": y, "count": 1}]


# --- terrain ------------------------------------------------------------------------------

def cliff_area(w, lua, number):
    """64x64 around a cliff, on a map as the game itself makes it: ours have none."""
    name = f"cliffs-{number}"
    x, y = map(int, lua(w, f"""
        local settings = game.surfaces['nauvis'].map_gen_settings
        settings.seed = {number * 1000}
        local s = game.create_surface('{name}', settings)
        s.request_to_generate_chunks({{0, 0}}, 7) s.force_generate_chunk_requests()
        local all = s.find_entities_filtered{{type = 'cliff'}}
        local p = all[math.ceil(#all / 2)].position
        s.request_to_generate_chunks(p, 3) s.force_generate_chunk_requests()
        rcon.print(math.floor(p.x) .. ' ' .. math.floor(p.y))""").split())
    return World(w.rcon, x - 32, y - 32, 64, 64, name)


@pytest.mark.parametrize("number", [1, 2, 5])
def test_every_free_tile_accepts_a_chest(w, lua, number):
    m = cliff_area(w, lua, number)
    ground = m.terrain()[0]
    accepted = lua(m, f"""
        local out = {{}}
        for y = {m.y0}, {m.y0 + 63} do for x = {m.x0}, {m.x0 + 63} do
          out[#out + 1] = s.can_place_entity{{name = 'wooden-chest', position = {{x + 0.5, y + 0.5}}, force = 'player',
            build_check_type = defines.build_check_type.manual}} and '1' or '0'
        end end
        rcon.print(table.concat(out))""")
    free = [(x, y) for y in range(64) for x in range(64) if ground[y][x] == "."]
    assert len(free) > 1000 and "C" in "".join(ground)
    assert [(x, y) for x, y in free if accepted[y * 64 + x] == "0"] == []


def test_terrain_shows_ore_and_building(w):
    w.reset([Ore("iron-ore", 2, 3, 1, 1), Ore("coal", 4, 3, 1, 1)])
    w.place("wooden-chest", 6, 3)
    ground, ore = w.terrain()
    assert ore[3][:8] == "..i.k..."
    assert ground[3][:8] == "......#."


def test_produced_counts_what_was_mined_and_made(w):
    """Unlike the contents of a chest it cannot be changed by hand."""
    w.reset([Ore("iron-ore", 2, 3, 6, 4)])
    chest = chains.drill_furnace_chest(w, 4, 4)
    ore, plates = w.produced("iron-ore"), w.produced("iron-plate")
    w.insert(*chest, "iron-plate", 100)
    w.run(3600)
    mined = w.produced("iron-ore")
    assert 14 <= mined - ore <= 15  # the last one falls right on the minute
    assert 12 <= w.produced("iron-plate") - plates <= 15
    w.reset()
    assert w.produced("iron-ore") == mined
