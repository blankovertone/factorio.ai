"""Step 3: the same faults on pieces of real maps. Needs the library of
`python -m tasks.lands`; the maps that are missing are collected first."""

import json

import pytest
from situations import finish

from game.world import GameError, World
from tasks import lands, real, teacher
from tasks.episode import MAX_ACTIONS, Action
from tasks.faults import NOT_REAL, RIGHT_AS_IS, SIZE, faults_in, generate
from tasks.lands import load
from tasks.measure import play

FAULTS = faults_in(3)
MAPS = range(1, 7)  # enough for these tests


@pytest.fixture(autouse=True, scope="module")
def few_maps(_world):
    """Only a few maps, so that a new worktree does not wait for all of them."""
    lands.collect(_world, [n for n in MAPS if not lands._file(n).exists()])
    whole, real.maps_for = real.maps_for, lambda seed: MAPS
    yield
    real.maps_for = whole


def test_training_and_test_maps_never_meet():
    maps = [n for _, m in lands.MAPS.values() for n in m]
    assert len(set(maps)) == len(maps)
    assert {lands.maps_for(s)[0] for s in (0, 1_000_000, 2_999_999, 3_000_000, 4_000_000)} == {1, 1001, 3001, 4001}
    with pytest.raises(ValueError, match="no maps"):
        lands.maps_for(5_000_000)


def test_same_seed_same_situation():
    assert [generate(s, step=3) for s in range(50)] == [generate(s, step=3) for s in range(50)]
    assert {generate(s, step=3).fault for s in range(300)} == set(FAULTS)
    for s in range(50):
        assert generate(s, generate(s, step=3).fault, 3) == generate(s, step=3)


@pytest.mark.parametrize("fault", NOT_REAL)
def test_no_water_or_cliff_is_made_up(fault):
    with pytest.raises(ValueError, match="step 3"):
        generate(1, fault, 3)


@pytest.mark.parametrize("fault", FAULTS)
def test_the_chain_stands_where_it_can_stand(fault):
    for seed in range(60):
        s = generate(seed, fault, 3)
        land, cut = load(s.cut.number), s.cut
        drill = s.chain[0]
        under = land.ore[cut.y + drill.y:cut.y + drill.y + 2, cut.x + drill.x:cut.x + drill.x + 2]
        assert len(set(under.flat) - {"."}) == 1, "one kind of ore"
        built = [t for p in (*s.chain, *s.changes.build) for t in p.tiles() if t not in s.changes.remove]
        assert not any(cut.blocked[y, x] for x, y in [*built, *s.changes.keep_free]), seed
        for o in s.changes.obstacles:
            assert cut.ground[o.y][o.x] == "T"
        assert bool(s.changes.obstacles) == (fault == "tree_in_way")


@pytest.mark.parametrize("seed", range(12))
def test_the_field_is_exactly_that_piece_of_the_map(env, seed):
    cut = generate(seed, "no_fault" if seed % 2 else "tree_in_way", 3).cut
    w, land = env.w.on_land(), load(cut.number)
    cut.lay(w)
    tiles = w.tiles()
    assert tiles["ground"] == cut.ground
    assert tiles["blocked"] == ["".join("01"[int(b)] for b in row) for row in cut.blocked]
    assert [[o["x"], o["y"], o["amount"]] for o in w.ores()] == [
        [int(x), int(y), n] for _, x, y, n in land.near("ores", cut.x, cut.y, SIZE) if 0 <= x < SIZE and 0 <= y < SIZE]


def test_the_library_is_what_world_map_shows(w):
    """The same map number, so the same map as the one people look at."""
    m, land = World.map(w.rcon, 2), load(2)
    x, y = m.x0 + lands.SIZE // 2, m.y0 + lands.SIZE // 2
    ground = ["".join(row) for row in land.ground[y:y + 64, x:x + 64]]
    assert m.terrain()[0] == ground


def test_maps_have_no_cliffs(w, lua):
    """DEC-38. With the settings of the game itself this map has them."""
    count = "rcon.print(s.count_entities_filtered{type = 'cliff'})"
    assert lua(World.map(w.rcon, 2), count) == "0"
    assert not any("cliff" in thing[0] for n in MAPS for thing in load(n).found["things"])


def test_only_real_land_is_laid(w):
    with pytest.raises(GameError, match="on_land"):
        w.lay(0, 0, [], [], [])


@pytest.mark.parametrize("fault", FAULTS)
def test_fault_is_real_and_the_script_repairs_it(env, fault):
    for seed in (1000, 1001):
        assert play(env, "idle", fault, seed, step=3).success == (fault in RIGHT_AS_IS)
        outcome = play(env, "script", fault, seed, step=3)
        assert outcome.success and outcome.waste == 0 and outcome.actions < MAX_ACTIONS, outcome


def test_same_observation_whatever_happened_before(env):
    first = [json.dumps(env.reset(s, step=3)) for s in range(6)]
    env.reset(5)  # the grass field in between
    env.step(Action("place", 1, 1, "wooden-chest"))
    assert [json.dumps(env.reset(s, step=3)) for s in reversed(range(6))] == first[::-1]


def test_what_still_runs_on_the_other_field_does_not_count(env):
    """The game counts what was made on the whole server."""
    env.reset(1, "no_fault", product="iron-plate")
    env.reset(1, "ore_gone", 3, "iron-plate")
    assert finish(env)[1]["gained"]["made"] == 0
    env.reset(1, "no_fault", 3, "iron-plate")
    env.reset(1, "ore_gone", product="iron-plate")
    assert finish(env)[1]["gained"]["made"] == 0


def test_the_script_does_not_dig_where_two_ores_meet(env):
    """A drill mixes them and the chain gets stuck."""
    observation = env.reset(1, "ore_gone", 3, "iron-ore")
    view = teacher.View(observation)
    x, y = next(t for t in sorted(view.ore) if view.ore_under(*t) >= teacher.ENOUGH_ORE)
    mixed = json.loads(json.dumps(observation))
    next(o for o in mixed["ores"] if (o["x"], o["y"]) == (x, y))["name"] = "stone"
    view = teacher.View(mixed)
    assert view.ore_under(x, y) == view.ore_under(x - 1, y) == view.ore_under(x, y - 1) == 0
