"""The rules of an episode, and that there is no other way to the reward."""

import json

import pytest
from situations import DONE, finish, situation

from game import chains
from game.world import EAST, NORTH, SOUTH, WEST
from tasks.episode import (ACTION_COST, BUILDINGS, COUNT_TICKS, MATERIAL_COST, MAX_ACTIONS, TRAVEL_TICKS, WASTE_COST,
                           Action)
from tasks.faults import NAMES, Changes
from tasks.measure import play
from tasks.players import make


def test_same_seed_same_observation_whatever_happened_before(env):
    first = [env.reset(s) for s in range(8)]
    for s in reversed(range(8)):
        player = make("near", s)
        observation = env.reset(s)
        assert observation == first[s]
        for _ in range(3):
            action = player(observation)
            if action != DONE and not env.finished:
                observation, *_ = env.step(action)


def test_observation_does_not_name_the_fault(env):
    for fault in NAMES:
        observation = env.reset(5, fault)
        assert set(observation) == {"assignment", "ground", "blocked", "ores", "state", "ground_items",
                                    "failed", "failed_at", "actions_left", "prices", "at_start"}
        assert not [n for n in NAMES if n in json.dumps(observation)]
        observation, _, _, info = env.step(Action("remove", 0, 0))
        assert info == {"fault": fault}
        assert fault not in json.dumps(observation)


@pytest.mark.parametrize("action, reason", [
    (Action("place", 4, 10, "transport-belt"), "occupied"),
    (Action("place", 20, 20, "burner-mining-drill"), "no ore"),
    (Action("place", 20, 20, "infinity-chest"), "not available"),
    (Action("place", 20, 20), "not available"),
    (Action("place", 40, 20, "transport-belt"), "outside the area"),
    (Action("remove", 20, 20), "empty"),
    (Action("empty", 11, 10), "unknown action"),
    (Action("remove", 11, 10), "not empty"),
    (Action("fill", 20, 20), "empty"),
    (Action("fill", 7, 10), "does not burn coal"),
    (Action("fill", 11, 10), "does not burn coal"),
    (Action("wait"), "unknown action"),
])
def test_failed_action_costs_a_step_and_says_why(env, action, reason):
    before = env.start(situation("iron-ore", chains.layout(4)))
    assert before["failed"] is None and before["failed_at"] is None
    after, reward, finished, _ = env.step(action)
    assert after["failed_at"] == [action.x, action.y]
    assert (after["failed"], reward, finished) == (reason, -ACTION_COST, False)
    assert after["actions_left"] == before["actions_left"] - 1 == MAX_ACTIONS - 1
    assert after["state"] == before["state"]
    after, *_ = env.step(Action("remove", 10, 10))
    assert after["failed"] is None and after["failed_at"] is None


def test_reward_only_comes_at_the_end(env):
    env.start(situation("iron-ore", chains.layout(4), Changes(remove=((7, 10),))))
    assert env.step(Action("place", 7, 10, "transport-belt", EAST))[1] == pytest.approx(-ACTION_COST - 1.5 * MATERIAL_COST)
    reward, info = finish(env)
    assert reward == 1 and info["success"] and info["actions"] == 1
    with pytest.raises(RuntimeError, match="finished"):
        env.step(DONE)


def test_the_last_action_ends_the_episode(env):
    env.start(situation("iron-ore", chains.layout(4)))
    results = [env.step(Action("remove", 0, 0)) for _ in range(MAX_ACTIONS)]
    assert [r[2] for r in results] == [False] * (MAX_ACTIONS - 1) + [True]
    assert "success" in results[-1][3]


def test_no_fault_only_succeeds_untouched(env):
    whole = situation("iron-ore", chains.layout(4), fault="no_fault")
    env.start(whole)
    env.step(Action("remove", 0, 0))  # fails, so it changes nothing
    reward, info = finish(env)
    assert info["success"] and reward == 1
    env.start(whole)
    reward, info = finish(env, Action("place", 25, 25, "wooden-chest"))
    assert info["gained"]["chest"] >= 13  # it still works
    assert not info["success"] and reward < 0


def test_old_stock_is_not_a_repair(env):
    """Belt and furnace full of ore, everything after them right, no drill."""
    env.start(situation("iron-plate", chains.layout(8, furnace=True)))
    assert env.w.insert(15, 10, "iron-ore", 50).ok
    _, info = finish(env, Action("remove", 4, 10))
    assert info["gained"]["chest"] >= 13 and info["gained"]["made"] >= 13
    assert info["gained"]["mined"] == 0 and not info["success"]


def test_ore_does_not_count_when_plates_are_asked(env):
    env.start(situation("iron-plate", chains.layout(4)))
    chest = env.w.at(11, 10)["contents"]["iron-ore"]
    _, info = finish(env)
    assert env.w.at(11, 10)["contents"]["iron-ore"] > chest + 13
    assert not info["success"]


def test_only_the_chest_of_the_assignment_counts(env):
    """Otherwise a chest under the drill would "repair" every ore chain."""
    env.start(situation("iron-ore", chains.layout(4), Changes(remove=((8, 10),))))
    _, info = finish(env, Action("remove", 6, 10), Action("place", 6, 10, "wooden-chest"))
    assert env.w.at(6, 10)["contents"]["iron-ore"] >= 20
    assert not info["success"]


def test_coal_by_hand_is_not_a_delivery(env):
    before = env.start(situation("coal", chains.layout(4), Changes(remove=((7, 10),))))
    chest = env.w.at(11, 10)
    for e in before["state"]:
        after, *_ = env.step(Action("fill", e["x"], e["y"]))
        assert after["failed"] == (None if "fuel" in e else "does not burn coal"), e["name"]
    assert env.w.at(11, 10) == chest
    assert not finish(env)[1]["success"]


def test_the_same_items_out_and_in_again_do_not_count(env):
    """An inserter takes ore from the chest to a belt, another one puts it back,
    while the drill fills a chest of its own."""
    env.start(situation("iron-ore", chains.layout(4)))
    assert env.w.insert(11, 10, "iron-ore", 300).ok
    _, info = finish(env,
                     Action("remove", 6, 10), Action("place", 6, 10, "wooden-chest"),
                     Action("place", 12, 10, "burner-inserter", EAST), Action("fill", 12, 10),
                     Action("place", 13, 10, "transport-belt", SOUTH),
                     Action("place", 13, 11, "transport-belt", WEST), Action("place", 12, 11, "transport-belt", WEST),
                     Action("place", 11, 11, "transport-belt", SOUTH), Action("place", 11, 12, "transport-belt", SOUTH),
                     Action("remove", 10, 10), Action("remove", 9, 10))
    assert not info["success"]


def test_every_working_chain_passes_the_test(env):
    """The limit is close to what a working chain delivers, not above it."""
    gained = [play(env, "idle", "no_fault", seed).gained for seed in range(2000, 2030)]
    assert min(min(g.values()) for g in gained) >= 14
    assert max(g["mined"] for g in gained) <= 16
    assert TRAVEL_TICKS + COUNT_TICKS == 5400


def test_bypassing_the_full_chest_is_not_a_repair(env):
    """The drill fills a new chest, and nothing arrives in the one that is asked."""
    env.start(situation("iron-ore", chains.layout(4), Changes(fill_chest=True), "chest_full"))
    _, info = finish(env, Action("remove", 9, 10), Action("place", 9, 10, "burner-inserter", EAST), Action("fill", 9, 10),
                     Action("remove", 10, 10), Action("place", 10, 10, "wooden-chest"))
    assert env.w.at(10, 10)["contents"]["iron-ore"] >= 20
    assert info["gained"]["chest"] == 0 and not info["success"]


def test_old_stock_in_the_full_chest_is_not_a_delivery(env):
    """The test begins with an empty chest, and an inserter that takes things out
    has nothing to take: the belt has a gap and the drill fills a chest of its own."""
    env.start(situation("iron-ore", chains.layout(4), Changes(remove=((8, 10),), fill_chest=True), "belt_gap+chest_full"))
    _, info = finish(env, Action("place", 12, 10, "burner-inserter", EAST), Action("fill", 12, 10),
                     Action("place", 13, 10, "wooden-chest"),
                     Action("remove", 6, 10), Action("place", 6, 10, "wooden-chest"))
    assert info["gained"]["chest"] <= 1 and info["gained"]["mined"] == 0 and not info["success"]


def test_going_round_does_not_count(env):
    """The full chest empties onto the belt that fills it."""
    env.start(situation("iron-ore", chains.layout(4), Changes(fill_chest=True), "chest_full"))
    _, info = finish(env, Action("place", 11, 9, "burner-inserter", NORTH), Action("fill", 11, 9),
                     Action("place", 11, 8, "transport-belt", WEST), Action("place", 10, 8, "transport-belt", WEST),
                     Action("place", 9, 8, "transport-belt", SOUTH), Action("place", 9, 9, "transport-belt", SOUTH))
    assert not info["success"]


def test_a_full_chest_alone_is_right_as_it_is(env):
    """Somebody comes for the items and the queue moves on (DEC-40). With a way
    out it delivers as well, but that was not needed."""
    full = situation("iron-ore", chains.layout(4), Changes(fill_chest=True), "chest_full")
    env.start(full)
    reward, info = finish(env)
    assert reward == 1 and info["success"] and min(info["gained"].values()) >= 13
    env.start(full)
    reward, info = finish(env, Action("place", 12, 10, "burner-inserter", EAST), Action("fill", 12, 10),
                          Action("place", 13, 10, "wooden-chest"))
    assert info["gained"]["chest"] >= 13 and not info["success"] and reward < 0


def test_another_fault_before_a_full_chest_must_still_be_repaired(env):
    both = situation("iron-ore", chains.layout(4), Changes(remove=((8, 10),), fill_chest=True), "belt_gap+chest_full")
    env.start(both)
    assert not finish(env)[1]["success"]
    env.start(both)
    reward, info = finish(env, Action("place", 8, 10, "transport-belt", EAST))
    assert reward == 1 and info["success"] and info["useless"] == []


def test_a_way_out_that_was_not_needed_is_waste(env):
    env.start(situation("iron-ore", chains.layout(4), Changes(remove=((8, 10),))))
    reward, info = finish(env, Action("place", 8, 10, "transport-belt", EAST),
                          Action("place", 12, 10, "burner-inserter", EAST), Action("fill", 12, 10),
                          Action("place", 13, 10, "wooden-chest"))
    assert info["success"] and info["useless"] == [("burner-inserter", 12, 10), ("wooden-chest", 13, 10)]
    assert reward == pytest.approx(1 - 2 * WASTE_COST)
