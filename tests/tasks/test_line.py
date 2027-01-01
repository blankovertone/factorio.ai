"""How the finished line looks (DEC-41 to DEC-43): its price, and that the script
and the reward want the same."""

from dataclasses import replace

import pytest
from situations import DONE, finish, situation

from game import chains
from game.chains import Part
from game.world import EAST, NORTH, SOUTH, Ore
from tasks import line, teacher
from tasks.episode import ACTION_COST, MATERIAL_COST, MAX_ACTIONS, WASTE_COST, Action, entity_at
from tasks.faults import NAMES, Changes
from tasks.parts import UNDERGROUND_REACH

BELT, END = 1.5 * MATERIAL_COST, 8.75 * MATERIAL_COST
OPEN, WATER = ["0" * 9], ["001111000"]


def pair(a, b, blocked):
    return 2 * (ACTION_COST + END) + line.passage((a, 0), (b, 0), blocked, END)


def test_over_open_ground_belts_are_cheaper_however_long():
    for n in range(1, UNDERGROUND_REACH + 1):
        assert pair(0, n, OPEN) > (n + 1) * (ACTION_COST + BELT)


def test_under_an_obstacle_the_shortest_pair_wins():
    # Two actions: less than turning aside and back around one single tile.
    assert pair(1, 6, WATER) == pair(6, 1, WATER) == pytest.approx(2 * ACTION_COST)
    assert pair(0, 6, WATER) > pair(1, 6, WATER) + ACTION_COST + BELT
    assert pair(1, 6, WATER) < ACTION_COST + 3 * (ACTION_COST + BELT)


def test_a_price_for_the_looks_never_changes_a_line_that_works():
    assert 2 * line.BEND_COST < ACTION_COST
    another_drill = 2 * ACTION_COST + 14 * MATERIAL_COST
    assert 3 * line.DRY_TILE_COST < another_drill
    ore = {(0, 0): 500, (1, 0): line.FRESH, (0, 1): 2}
    assert line.dry((0, 0), ore) == 2 * line.DRY_TILE_COST
    assert line.dry((0, 0), ore, chosen=True) == 2 * line.LONE_DRILL_COST < another_drill + ACTION_COST


def test_nothing_useful_costs_more_per_action_than_a_useless_drill(env):
    """That is what test_any_success_beats_any_failure counts with."""
    worst = ACTION_COST + env.prices["burner-mining-drill"] + WASTE_COST
    drill = ACTION_COST + env.prices["burner-mining-drill"] / 2 + 2 * line.LONE_DRILL_COST  # and it needs coal
    under = ACTION_COST + END + (UNDERGROUND_REACH - 1) * line.OPEN_TILE_COST / 2
    assert max(drill, under, ACTION_COST + BELT + line.BEND_COST) < worst


def play(env, observation):
    actions, total = [], 0.0
    while (action := teacher.script(observation)) != DONE:
        actions.append(action)
        observation, reward, *_ = env.step(action)
        assert observation["failed"] is None, action
        total += reward
    reward, info = finish(env)
    assert info["success"] and info["waste"] == 0
    return actions, total + reward, info


@pytest.mark.parametrize("step, faults", [(2, NAMES), (5, ("assembler_between", "assembler_row", "assembler_group"))])
def test_the_reward_is_what_the_script_counted_on(env, step, faults):
    for i, fault in enumerate(faults):
        for seed in range(1500 + 3 * i, 1503 + 3 * i):
            observation = env.reset(seed, fault, step)
            view = teacher.View(observation)
            expected = teacher._best_way(view, MAX_ACTIONS).cost + sum(view.cleaning(e) for e in view.entities)
            assert play(env, observation)[1] == pytest.approx(1 - expected), (fault, seed)


@pytest.mark.parametrize("seed, product, ends, bends", [
    (2_900_008, "copper-plate", ((22, 16), (18, 16)), 0),
    (2_900_009, "iron-ore", ((7, 6), (7, 10)), 3),
    (2_900_101, "iron-ore", ((19, 20), (19, 24)), 4),
    (2_900_104, "copper-plate", ((14, 19), (18, 19)), 3),
    (2_900_113, "copper-plate", ((6, 21), (6, 17)), 3),
    (2_900_135, "stone", ((27, 15), (27, 11)), 4),
])
def test_the_underground_lies_where_koen_laid_it(env, seed, product, ends, bends):
    """His exercises 9, 10, 12, 13, 14 and 17."""
    _, _, info = play(env, env.reset(seed, "assembler_group", 5, product))
    at = {(e["x"], e["y"]): e for e in env.state}
    assert [(a, b) for a, b in env.w.links() if at[a].get("underground") == "entrance"] == [ends]
    assert info["line"] == pytest.approx(bends * line.BEND_COST - 2 * END)


def test_a_new_drill_stands_fully_on_fresh_ore(env):
    """Koen, exercise 5. It was half on the old, empty ore, to save one belt."""
    play(env, env.reset(2_900_004, "ore_gone", 2, "iron-plate"))
    drills = [(e["x"], e["y"]) for e in env.state if e["name"] == "burner-mining-drill"]
    assert drills == [(16, 22)]


@pytest.mark.parametrize("seed", [500_012, 500_017, 500_028, 500_045])
def test_the_only_drill_stands_where_the_yield_is_highest(env, seed):
    """Koen, 2027-01-01. In each of these it stood on two tiles of ore, to save belts."""
    observation = env.reset(seed, "only_chest", 8)
    view = teacher.View(observation)
    _, total, info = play(env, observation)
    ore = {(o["x"], o["y"]) for o in observation["ores"]}
    (drill,) = [e for e in env.state if e["name"] == "burner-mining-drill"]
    assert {(drill["x"] + i, drill["y"] + j) for i in (0, 1) for j in (0, 1)} <= ore

    # The player that saves those belts all the same gets less for it.
    observation = env.reset(seed, "only_chest", 8)
    cheap = teacher.View(observation)
    cheap._priced = lambda actions, cost, need, here: teacher.Work(actions, c := cost - cheap.free_end(need.name), c)
    short = teacher._best_way(cheap, MAX_ACTIONS).needs()
    assert line.dry((short[0].x, short[0].y), view.ore) == 2 * line.DRY_TILE_COST
    less = sum(env.step(a)[1] for need in short for a in view.work(need).actions)
    reward, info = finish(env)
    assert info["success"] and info["line"] >= 2 * line.LONE_DRILL_COST and less + reward < total


def test_what_half_a_drill_costs_depends_on_who_put_it_there(env):
    """One that stood there stays cheap, or a line that works would be rebuilt (as in
    test_an_ugly_line_that_works_stays). With two of them the player fills a field."""
    parts = chains.layout(4)
    half = replace(situation("iron-ore", parts), ore=(Ore("iron-ore", 4, 10, 1, 2, 900), Ore("iron-ore", 6, 8, 1, 2, 900)), fault="no_fault")
    env.start(half)
    assert finish(env)[1]["line"] == pytest.approx(2 * line.DRY_TILE_COST)
    gone = replace(half, changes=Changes(remove=((4, 10),)), fault="belt_gap")
    drill = [Action("place", 4, 10, "burner-mining-drill", EAST), Action("fill", 4, 10)]
    second = [Action("place", 5, 8, "burner-mining-drill", SOUTH), Action("fill", 5, 8)]
    env.start(gone)
    assert finish(env, *drill)[1]["line"] == pytest.approx(2 * line.LONE_DRILL_COST)
    env.start(gone)
    assert finish(env, *drill, *second)[1]["line"] == pytest.approx(4 * line.DRY_TILE_COST)


@pytest.mark.parametrize("seed", [2_900_009, 2_900_101, 2_900_104, 2_900_122])
def test_the_old_line_is_only_touched_when_the_new_one_is_there(env, seed):
    """First what is new, then the connection, last the cleaning up (DEC-42)."""
    observation = env.reset(seed, "assembler_group", 5)
    phases = []
    while (action := teacher.script(observation)) != DONE:
        taken = entity_at(observation["state"], action.x, action.y)
        phases.append("new" if not taken else "clean up" if action.kind == "remove" else "connect")
        observation, *_ = env.step(action)
        if action.kind == "fill":
            phases.pop()  # belongs to what was just placed
    assert phases == sorted(phases, key=["new", "connect", "clean up"].index)
    assert {"new", "connect"} <= set(phases)


def test_an_ugly_line_that_works_stays(env):
    """Four bends too many and three tiles without ore under the drill."""
    parts = (Part("burner-mining-drill", 4, 10, 2, EAST, 20),
             *(Part("transport-belt", x, y, direction=d) for x, y, d in
               ((6, 10, EAST), (7, 10, SOUTH), (7, 11, EAST), (8, 11, NORTH), (8, 10, EAST))),
             Part("burner-inserter", 9, 10, direction=EAST, coal=5), Part("wooden-chest", 10, 10))
    ugly = replace(situation("iron-ore", chains.layout()), chain=parts, ore=(Ore("iron-ore", 4, 10, 1, 1, 900),),
                   fault="no_fault")
    actions, total, info = play(env, env.start(ugly))
    assert actions == [] and total == pytest.approx(1 - 4 * line.BEND_COST - 3 * line.DRY_TILE_COST)


def test_a_failure_gets_no_price_for_its_looks(env):
    env.start(situation("iron-ore", chains.layout(4, corner=True)))
    _, info = finish(env, Action("remove", 4, 10))
    assert not info["success"] and info["line"] == 0
