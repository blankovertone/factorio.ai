"""The faults are real and the script repairs them, with the best reward."""

import json
from dataclasses import replace

import pytest
from situations import DONE, finish, situation

from game import chains
from game.world import EAST, WEST
from tasks import teacher
from tasks.episode import ACTION_COST, MAX_ACTIONS, Action, entity_at
from tasks.faults import NAMES, RIGHT_AS_IS, WITH_OBSTACLE, Changes
from tasks.measure import play

SEEDS = range(1000, 1004)


def repair(env, observation):
    """Lets the script play to the end: the whole reward and the info."""
    total, finished = 0.0, False
    while not finished:
        observation, reward, finished, info = env.step(teacher.script(observation))
        total += reward
    return total, info


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("fault", NAMES)
def test_fault_is_real_and_the_script_repairs_it(env, fault, seed):
    idle = play(env, "idle", fault, seed)
    assert idle.success == (fault in RIGHT_AS_IS)
    outcome = play(env, "script", fault, seed)
    assert outcome.success and outcome.waste == 0, outcome
    assert (outcome.actions == 0) == (fault in RIGHT_AS_IS)
    assert outcome.reward > idle.reward or fault in RIGHT_AS_IS


@pytest.mark.parametrize("fault", [f for f in WITH_OBSTACLE if f != "tree_in_way"])
def test_nothing_useless_stays_behind_at_an_obstacle(env, fault):
    """Koen: old belts beyond the water get in the way of later ones."""
    for seed in range(1100, 1104):
        _, info = repair(env, env.reset(seed, fault))
        assert info["success"] and info["useless"] == [], seed
        assert info["actions"] <= MAX_ACTIONS, seed  # cleaning up included

        # The same with a belt too many, once cleaned up and once left there.
        tile = next((x, y) for y in range(32) for x in range(32) if env.reset(seed, fault)["ground"][y][x] == "."
                    and (x, y) not in env.situation.changes.keep_free)
        extra = Action("place", *tile, "transport-belt", EAST)
        env.reset(seed, fault)
        tidy, info = repair(env, env.step(extra)[0])
        assert info["success"] and info["useless"] == [], seed
        env.reset(seed, fault)
        untidy, observation = 0.0, env.step(extra)[0]
        while (todo := teacher.plan(observation)[0])[0]:
            observation, reward, *_ = env.step(todo[1][0])
            untidy += reward
        reward, info = finish(env)
        assert info["success"] and ("transport-belt", *tile) in info["useless"], seed
        assert tidy > untidy + reward


@pytest.mark.parametrize("fault, seeds", [(f, 12 if f.endswith("_wide") else 4) for f in NAMES])
def test_underground_belts_only_go_under_something(env, fault, seeds):
    """Koen: on open ground a plain belt simply goes around."""
    for seed in range(1300, 1300 + seeds):
        observation = env.reset(seed, fault)
        ground = observation["ground"]
        while (action := teacher.script(observation)) != DONE:
            observation, *_ = env.step(action)
        for (x1, y1), (x2, y2) in env.w.links():
            if all(entity_at(env.state, *t)["name"] == "underground-belt" for t in ((x1, y1), (x2, y2))):
                under = [ground[y][x] for x in range(min(x1, x2), max(x1, x2) + 1)
                         for y in range(min(y1, y2), max(y1, y2) + 1)][1:-1]
                assert set(under) - {"."}, (seed, x1, y1, x2, y2)


def test_old_belts_behind_the_water_are_cleaned_up(env):
    """A new belt goes right past the old one, which then carries nothing."""
    parts = chains.layout(8)
    around = [Action("remove", 6, 10), Action("place", 6, 10, "transport-belt", 4),
              *(Action("place", x, 11, "transport-belt", EAST) for x in range(6, 15)),
              Action("place", 15, 11, "burner-inserter", 0)]
    env.start(situation("iron-ore", parts, Changes(remove=((8, 10), (9, 10)))))
    for action in around:
        observation, *_ = env.step(action)
    before = len(observation["state"])
    total, info = repair(env, observation)
    assert info["success"] and info["waste"] == 0 and len(env.state) < before


def test_the_script_finds_the_cheapest_way(env, monkeypatch):
    """The bound that makes the search fast must not hide a better way."""
    cases = [(f, s) for f in ("ore_gone", "chest_full", "belt_reversed", "cliff_between", "water_wide", "cliff_wide")
             for s in range(3)]
    views = [teacher.View(env.reset(s, f)) for f, s in cases]
    found = [teacher._best_way(v, MAX_ACTIONS).cost for v in views]

    class Nothing(dict):
        def get(self, key, default=None):
            return 0.0
    monkeypatch.setattr(teacher, "_at_least", lambda view: Nothing())
    assert found == pytest.approx([teacher._best_way(v, MAX_ACTIONS).cost for v in views])


def test_the_script_ignores_what_failed(env):
    env.reset(3, "belt_gap")
    observation, *_ = env.step(Action("remove", 0, 0))
    assert observation["failed_at"] == [0, 0]
    assert teacher.plan(observation) == teacher.plan(observation | {"failed": None, "failed_at": None})


def test_the_script_goes_by_blocked_and_not_by_the_letter(env):
    """Later worlds have other obstacles, such as lava."""
    observation = env.reset(3, "water_wide")
    lava = json.loads(json.dumps(observation).replace("~", "L"))
    assert teacher.plan(lava) == teacher.plan(observation)


def test_an_old_drill_and_furnace_are_cleaned_up(env):
    observation = env.start(situation("iron-ore", chains.layout(4), Changes(
        remove=((7, 10),), build=(chains.Part("stone-furnace", 20, 20, 2), chains.Part("burner-mining-drill", 3, 12, 2)))))
    total, info = repair(env, observation)
    assert info["success"] and info["waste"] == 0 and info["actions"] == 3
    assert total == pytest.approx(1 - 3 * ACTION_COST - env.prices["transport-belt"])


def test_a_turned_drill_is_turned_back_where_it_stands(env):
    """In one action, with its coal. Not moved, and no belts laid to where it drops now."""
    for seed in range(1400, 1410):
        observation = env.reset(seed, "drill_turned")
        good = env.situation.chain[0]
        while (action := teacher.script(observation)) != DONE:
            observation, *_ = env.step(action)
        assert env.actions == 1 and env.spent == 0
        assert entity_at(env.state, good.x, good.y)["direction"] == good.direction


def actions_of_the_script(env, observation):
    actions = []
    while (action := teacher.script(observation)) != DONE:
        actions.append(action)
        observation, *_ = env.step(action)
        assert observation["failed"] is None, action
    return actions


def test_reversed_belts_are_turned_and_go_on_straight(env):
    """The way Koen does it: over each of the three, in one action. The direction
    of the last one makes no difference for the inserter, but it looks wrong."""
    actions = actions_of_the_script(env, env.reset(2_900_001, "belt_reversed", 2, "copper-ore"))
    assert actions == [Action("place", x, 4, "transport-belt", EAST) for x in (22, 21, 20)]
    assert finish(env)[0] == 1 and env.spent == 0


def test_an_inserter_with_a_plate_in_its_hand_is_not_turned_to_the_furnace(env):
    """The furnace would not take it, and the inserter would wait forever."""
    parts = chains.layout(4, furnace=True)
    turned = chains.Part("burner-inserter", 10, 10, direction=WEST, coal=5)
    observation = env.start(situation("iron-plate", parts, Changes(remove=((10, 10),), build=(turned,))))
    place = Action("place", 10, 10, "burner-inserter", EAST)
    assert [actions for _, actions in teacher.plan(observation)] == [[place]]
    inserter = entity_at(observation["state"], 10, 10)
    empty = json.loads(json.dumps(observation))
    entity_at(empty["state"], 10, 10).update(contents={}, fuel=[])  # how an empty list comes from the game
    assert [actions for _, actions in teacher.plan(empty)] == [[place, Action("fill", 10, 10)]]
    inserter["contents"]["iron-plate"] = 1
    assert [actions for _, actions in teacher.plan(observation)] == [[Action("remove", 10, 10), place, Action("fill", 10, 10)]]


BELTS = ("transport-belt", "underground-belt")


def between_belts(env):
    """Inserters that take from a belt and drop on a belt."""
    links, name = env.w.links(), {(e["x"], e["y"]): e["name"] for e in env.w.state()}
    return [b for a, b in links for c, d in links
            if b == c and name[b] == "burner-inserter" and name[a] in BELTS and name[d] in BELTS]


@pytest.mark.parametrize("step, fault, seed", [
    (2, "water_wide", 3_011_000), (2, "water_wide", 3_011_011), (2, "cliff_wide", 3_011_013), (2, "cliff_between", 90_000),
    (5, "assembler_row", 90_003)])
def test_a_belt_goes_on_as_a_belt_and_not_through_an_inserter(env, step, fault, seed):
    """Koen, DEC-39. The script did this in each of these: it was cheaper than
    taking a belt away and laying it again."""
    actions = actions_of_the_script(env, env.reset(seed, fault, step))
    assert between_belts(env) == []
    assert not [a for a in actions if a.kind == "remove" and Action("place", a.x, a.y, "transport-belt") in
                [Action(b.kind, b.x, b.y, b.name) for b in actions]], "a belt was taken away to lay it again"
    _, info = finish(env)
    assert info["success"] and info["waste"] == 0


def test_an_inserter_between_belts_is_the_last_resort(env):
    """Two actions left and a gap of two tiles to the side: a coal inserter and
    nothing else makes it. With more actions it lays belts."""
    parts = [*chains.layout(1)[:1], *(chains.Part("transport-belt", x, 0) for x in (2, 3, 4)),
             *(chains.Part("transport-belt", x, 2) for x in (4, 5, 6)),
             chains.Part("burner-inserter", 7, 2, coal=5), chains.Part("wooden-chest", 8, 2)]
    observation = env.start(situation("coal", parts))
    kinds = {left: [a.name for _, actions in teacher.plan(observation | {"actions_left": left}) for a in actions]
             for left in (1, 30)}
    assert kinds == {1: ["burner-inserter"], 30: ["transport-belt", "transport-belt"]}


@pytest.mark.parametrize("product", ["iron-ore", "coal", "copper-plate"])
def test_a_full_chest_is_left_alone(env, product):
    """It is a buffer: what comes before it waits (Koen, DEC-40)."""
    chain = chains.layout(2, furnace=product.endswith("plate"))
    total, info = repair(env, env.start(situation(product, chain, Changes(fill_chest=True), "chest_full")))
    assert info["success"] and info["waste"] == 0 and info["actions"] == 0 and total == 1


def test_a_furnace_that_made_steel_out_of_the_full_chest(env):
    """Seed 90000 of step 4: the turned inserter put plates back into the furnace.
    The steel did not fit in the full chest and the furnace stood still."""
    chain = chains.layout(furnace=True)
    turned = chains.Part("burner-inserter", 8, 10, direction=WEST, coal=9)
    cold = situation("iron-plate", chain, Changes(
        remove=((8, 10),), build=(turned,), fill_chest=True), "inserter_turned+chest_full")
    observation = env.start(replace(cold, warm_ticks=0))
    assert "steel-plate" in entity_at(observation["state"], 6, 10)["contents"]
    _, info = repair(env, observation)
    assert info["success"] and info["waste"] == 0 and info["actions"] <= 3


def test_script_uses_nothing_but_the_observation(env, monkeypatch):
    """What it gets passed through JSON, so nothing can come along with it."""
    observation = json.loads(json.dumps(env.reset(3, "water_between")))
    monkeypatch.setattr(env, "situation", None)
    assert teacher.script(observation) != DONE


@pytest.mark.parametrize("gone", [(4, 10), (6, 10), (10, 10), (11, 10), (13, 10), (14, 10)])
def test_script_replaces_whatever_is_missing(env, gone):
    """Not a fault of L1, but a learner makes such mistakes and needs an answer."""
    observation = env.start(situation("iron-plate", chains.layout(4, furnace=True), Changes(remove=(gone,))))
    while (action := teacher.script(observation)) != DONE:
        observation, *_ = env.step(action)
    assert finish(env)[1]["success"]


def test_script_does_not_undo_its_own_work(env):
    """It once planned a new furnace on top of the inserter that fills it."""
    parts = [p for p in chains.layout(4, furnace=True) if p.name != "burner-inserter" or p.x > 6]
    parts.insert(-3, chains.Part("transport-belt", 6, 0))
    observation = env.start(situation("iron-plate", parts, Changes(remove=((11, 10),))))
    while (action := teacher.script(observation)) != DONE:
        observation, *_ = env.step(action)
    assert finish(env)[1]["success"]
