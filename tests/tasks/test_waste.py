"""What stands useless at the end, and what it costs."""

import random

import pytest
from situations import DONE, finish, situation

from game import chains
from game.world import EAST, NORTH, SOUTH
from tasks import teacher
from tasks.episode import ACTION_COST, BUILDINGS, MATERIAL_COST, MAX_ACTIONS, WASTE_COST, Action
from tasks.faults import Changes
from tasks.parts import UNDERGROUND_REACH

GAP = Changes(remove=((8, 10),))
REPAIR = Action("place", 8, 10, "transport-belt", EAST)


def test_material_follows_the_recipes_of_the_game(env):
    raw = {name: price / MATERIAL_COST for name, price in env.prices.items()}
    # A belt: 1 plate and 1 gear of 2 plates make two. A drill: 3 gears, 3 plates
    # and a furnace of 5 stone.
    assert raw == pytest.approx({"transport-belt": 1.5, "burner-mining-drill": 14, "stone-furnace": 5,
                                 "burner-inserter": 3, "wooden-chest": 2, "underground-belt": 8.75})
    assert env.reset(1)["prices"] == env.prices


@pytest.mark.parametrize("name", BUILDINGS)
def test_placing_costs_material_and_removing_gives_it_back(env, name):
    env.start(situation("iron-ore", chains.layout(4)))
    x, y = 3, 12  # on the ore, for the drill
    assert env.step(Action("place", x, y, name))[1] == pytest.approx(-ACTION_COST - env.prices[name])
    assert env.step(Action("place", x, y, name))[1] == -ACTION_COST  # occupied: nothing was used
    assert env.step(Action("remove", x, y))[1] == pytest.approx(-ACTION_COST + env.prices[name])


def test_turning_and_putting_back_costs_no_material(env):
    """And taking away what was there already brings nothing in."""
    env.start(situation("iron-ore", chains.layout(4)))
    for action in (Action("remove", 4, 10), Action("place", 4, 10, "burner-mining-drill", SOUTH),
                   Action("remove", 7, 10), Action("place", 7, 10, "transport-belt", EAST)):
        assert env.step(action)[1] == -ACTION_COST
    env.step(Action("remove", 4, 10))
    # The same thing one tile further, or something else in its place, is an addition.
    for name, x, y in (("burner-mining-drill", 4, 11), ("wooden-chest", 4, 10)):
        assert env.step(Action("place", x, y, name))[1] == pytest.approx(-ACTION_COST - env.prices[name])


def test_replacing_costs_the_new_one_minus_what_the_old_one_gives_back(env):
    """What stood there at the start gives nothing back, and is free to put back."""
    env.start(situation("iron-ore", chains.layout(4)))
    belt, end = env.prices["transport-belt"], env.prices["underground-belt"]
    under, back = Action("place", 7, 10, "underground-belt", EAST, "entrance"), Action("place", 7, 10, "transport-belt", EAST)
    new = Action("place", 7, 12, "transport-belt", EAST)
    for action, material in (
            (Action("place", 7, 10, "transport-belt", SOUTH), 0), (under, end), (back, -end),  # there at the start
            (Action("place", 4, 10, "burner-mining-drill", SOUTH), 0),
            (new, belt), (Action("place", 7, 12, "transport-belt", SOUTH), 0),
            (Action("place", 7, 12, "underground-belt", EAST, "exit"), end - belt), (new, belt - end),
            (new, 0),  # occupied: nothing was used
            (Action("remove", 7, 12), -belt)):
        assert env.step(action)[1] == pytest.approx(-ACTION_COST - material), action
    assert env.spent == pytest.approx(0)


def test_replacing_back_and_forth_never_pays(env):
    """Whatever the order: the material only depends on what stands there now."""
    rng = random.Random(5)
    for _ in range(5):
        env.start(situation("iron-ore", chains.layout(4)))
        total = 0.0
        for n in range(1, MAX_ACTIONS):
            name = rng.choice(["transport-belt", "underground-belt", "burner-inserter"])
            action = rng.choice([Action("place", rng.randint(6, 9), 10, name, rng.choice([NORTH, EAST, SOUTH])),
                                 Action("remove", rng.randint(6, 9), 10)])
            total += env.step(action)[1]
            added = sum(env.prices[e["name"]] for e in env.state if (e["name"], e["x"], e["y"]) not in env.at_start)
            assert total == pytest.approx(-n * ACTION_COST - added)


def test_belts_beat_an_underground_pair_on_open_ground(env):
    """Up to the longest stretch that a pair can span, ends included."""
    belt, end = (ACTION_COST + env.prices[n] for n in ("transport-belt", "underground-belt"))
    assert (UNDERGROUND_REACH + 1) * belt < 2 * end


@pytest.mark.parametrize("name", BUILDINGS)
def test_leaving_it_costs_more_than_cleaning_up(env, name):
    """The same episode with the building left behind and taken away again."""
    x, y = 3, 12
    totals = []
    for clean in (False, True):
        env.start(situation("iron-ore", chains.layout(4), GAP))
        actions = [REPAIR, Action("place", x, y, name, SOUTH)] + [Action("remove", x, y)] * clean
        rewards = [env.step(a)[1] for a in actions]
        reward, info = finish(env)
        assert info["success"] and info["waste"] == (not clean)
        assert info["useless"] == ([] if clean else [(name, x, y)])
        totals.append(sum(rewards) + reward)
    assert totals[1] > totals[0]
    assert WASTE_COST > ACTION_COST


def test_any_success_beats_any_failure(env):
    """The worst success: every action but one builds the dearest thing, for
    nothing. The best failure: doing nothing. Both also pay for the factory."""
    worst = 1 - MAX_ACTIONS * (ACTION_COST + max(env.prices.values()) + WASTE_COST)
    assert worst > 0


def test_a_failure_costs_the_same_whether_the_factory_is_torn_down_or_not(env):
    def total(actions):
        env.start(situation("iron-ore", chains.layout(4), GAP))
        return sum(env.step(a)[1] for a in (*actions, DONE))
    idle = total([])
    assert idle == pytest.approx(-WASTE_COST * 6)  # drill, 3 belts, inserter and chest
    down = [Action("remove", x, 10) for x in (4, 6, 7, 9, 10)]
    assert total(down) == pytest.approx(idle - len(down) * ACTION_COST)
    junk = [Action("place", 20 + i, 20, "wooden-chest") for i in range(3)]
    assert total(junk) == pytest.approx(idle - 3 * (ACTION_COST + env.prices["wooden-chest"] + WASTE_COST))


@pytest.mark.parametrize("extra, useless", [
    # A belt that joins the route from the side, but brings nothing.
    ([Action("place", 7, 11, "transport-belt", NORTH)], {(7, 11)}),
    # A belt right beside it that goes the same way.
    ([Action("place", 7, 11, "transport-belt", EAST), Action("place", 8, 11, "transport-belt", EAST)], {(7, 11), (8, 11)}),
    # A drill that works, for a chest that nobody asked for.
    ([Action("place", 3, 12, "burner-mining-drill", SOUTH), Action("fill", 3, 12), Action("place", 4, 14, "wooden-chest")],
     {(3, 12), (4, 14)}),
    # An inserter that takes ore away from the route.
    ([Action("place", 7, 9, "burner-inserter", NORTH), Action("place", 7, 8, "wooden-chest")], {(7, 9), (7, 8)}),
    # A furnace with fuel that gets no ore.
    ([Action("place", 20, 20, "stone-furnace"), Action("fill", 20, 20)], {(20, 20)}),
    # A second drill on the same belt does help.
    ([Action("place", 5, 8, "burner-mining-drill", SOUTH), Action("fill", 5, 8)], set()),
])
def test_what_is_called_useless_can_go(env, extra, useless):
    """Taking all of it away changes nothing for the delivery."""
    wide = situation("iron-ore", chains.layout(4), GAP)
    env.start(wide)
    _, info = finish(env, REPAIR, *extra)
    assert info["success"] and {u[1:] for u in info["useless"]} == useless
    env.start(wide)
    _, without = finish(env, REPAIR, *extra, *(Action("remove", *t) for t in sorted(useless)))
    assert without["success"] and without["useless"] == []
    # 1: it can come in just before or after the minute starts.
    assert without["gained"]["chest"] >= info["gained"]["chest"] - 1


@pytest.mark.parametrize("fault", ["belt_gap", "chest_full", "water_wide"])
def test_what_is_called_useful_cannot_go(env, fault):
    """Without any single one of them it is no success."""
    actions, observation = [], env.reset(1200, fault)
    while (action := teacher.script(observation)) != DONE:
        actions.append(action)
        observation, *_ = env.step(action)
    _, info = finish(env)
    assert info["success"] and info["useless"] == []
    for e in [e for e in observation["state"] if (e["x"], e["y"]) != env.situation.chest]:
        env.reset(1200, fault)
        for action in actions:
            env.step(action)
        assert not finish(env, Action("remove", e["x"], e["y"]))[1]["success"], e["name"]
