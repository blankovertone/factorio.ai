"""Learning task 1 in the game: the faults are real, the script repairs them,
and there is no other way to the reward."""

import json
from dataclasses import replace

import pytest

from game import chains
from game.world import EAST, SOUTH, WEST, Ore, World
from tasks import show, teacher
from tasks.episode import ACTION_COST, COUNT_TICKS, MAX_ACTIONS, TRAVEL_TICKS, Action, Repair
from tasks.faults import NAMES, Changes, Situation
from tasks.measure import play
from tasks.players import make

SEEDS = range(1000, 1004)
DONE = Action("done")


@pytest.fixture
def env(w):
    return Repair(w)


def situation(product, parts, changes=Changes(), fault="belt_gap", amount=1000):
    """A chain with its drill on (4, 10), for tests that must know the tiles."""
    chain = tuple(replace(p, x=p.x + 4, y=p.y + 10) for p in parts)
    return Situation(0, fault, product, chain, (Ore(chains.PRODUCTS[product], 3, 9, 4, 4, amount),), changes, (), 3600)


def finish(env, *actions):
    for action in actions:
        _, _, finished, info = env.step(action)
        assert not finished
    _, reward, finished, info = env.step(DONE)
    assert finished
    return reward, info


# --- the faults and the script ------------------------------------------------------

@pytest.mark.parametrize("fault", NAMES)
def test_fault_is_real_and_the_script_repairs_it(env, fault):
    for seed in SEEDS:
        assert play(env, "idle", fault, seed).success == (fault == "no_fault"), seed
        outcome = play(env, "script", fault, seed)
        assert outcome.success, outcome
        assert (outcome.actions == 0) == (fault == "no_fault")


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


# --- observation, actions and reward --------------------------------------------------

def test_observation_does_not_name_the_fault(env):
    for fault in NAMES:
        observation = env.reset(5, fault)
        assert set(observation) == {"assignment", "ground", "ores", "state", "ground_items", "failed", "actions_left"}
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
    (Action("empty", 4, 10), "no chest"),
    (Action("fill", 20, 20), "empty"),
    (Action("fill", 7, 10), "does not burn coal"),
    (Action("fill", 11, 10), "does not burn coal"),
    (Action("wait"), "unknown action"),
])
def test_failed_action_costs_a_step_and_says_why(env, action, reason):
    before = env.start(situation("iron-ore", chains.layout(4)))
    after, reward, finished, _ = env.step(action)
    assert (after["failed"], reward, finished) == (reason, -ACTION_COST, False)
    assert after["actions_left"] == before["actions_left"] - 1 == MAX_ACTIONS - 1
    assert after["state"] == before["state"]
    assert env.step(Action("remove", 11, 10))[0]["failed"] is None


def test_reward_only_comes_at_the_end(env):
    env.start(situation("iron-ore", chains.layout(4), Changes(remove=((7, 10),))))
    assert env.step(Action("place", 7, 10, "transport-belt", EAST))[1] == -ACTION_COST
    reward, info = finish(env)
    assert reward == 1 and info["success"] and info["actions"] == 1
    with pytest.raises(RuntimeError, match="finished"):
        env.step(DONE)


def test_the_20th_action_ends_the_episode(env):
    env.start(situation("iron-ore", chains.layout(4)))
    results = [env.step(Action("remove", 0, 0)) for _ in range(MAX_ACTIONS)]
    assert [r[2] for r in results] == [False] * (MAX_ACTIONS - 1) + [True]
    assert "success" in results[-1][3]


# --- loopholes --------------------------------------------------------------------------

def test_no_fault_only_succeeds_untouched(env):
    whole = situation("iron-ore", chains.layout(4), fault="no_fault")
    env.start(whole)
    reward, info = finish(env, Action("remove", 0, 0))  # fails, so it changes nothing
    assert info["success"] and reward == 1
    env.start(whole)
    reward, info = finish(env, Action("place", 25, 25, "wooden-chest"))
    assert info["gained"]["chest"] >= 13  # it still works
    assert not info["success"] and reward == 0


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


# --- for the viewer -----------------------------------------------------------------------

def test_show_repairs_beside_the_chains_of_watch(w, lua):
    w.label("stays", 3, 3)
    w.place("wooden-chest", 5, 5)
    field = World(w.rcon, show.X0, show.Y0, as_is=True)
    frame = World(w.rcon, show.X0 - show.FRAME, show.Y0 - show.FRAME, show.FRAME_W, show.FRAME_H, as_is=True)
    try:
        assert show.show_one(field, frame, "tree_in_way", 1, pause=0.05)
        assert w.at(5, 5)
        texts = lua(w, "for _, id in pairs(rendering.get_all_ids()) do rcon.print(rendering.get_text(id)) end")
        assert "stays" in texts and "a tree is in the way" in texts and "repaired" in texts
    finally:
        frame.reset()
