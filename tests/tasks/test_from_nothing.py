"""Learning task 2, "build from nothing": the situations, and the script on them."""

from collections import Counter
from dataclasses import replace

import pytest

from tasks import build, teacher
from tasks.episode import MAX_ACTIONS, entity_at
from tasks.faults import ASSEMBLERS, DESCRIPTION, FROM_NOTHING, L2, NAMES, SIZE, _ore_tiles, _tiles, faults_in, generate
from tasks.from_nothing import GONE, SPARE, actions_to_build
from tasks.line import BELTS
from tasks.measure import environment, play

SEEDS = range(200)
CASES = [(step, fault) for step in L2.values() for fault in faults_in(step)]
OBSTACLES = faults_in(L2[4])
# Koen built these himself, from the ore and the chest (F92): exercises 21 to 25.
KOEN = {2_900_315: "iron-ore", 2_900_322: "stone", 2_900_328: "iron-plate", 2_900_324: "copper-plate", 2_900_323: "iron-plate"}


def left(s):
    """What of the chain still stands."""
    return [p for p in s.chain if (p.x, p.y) not in s.changes.remove]


@pytest.mark.parametrize("step", L2.values())
def test_same_seed_same_situation(step):
    situations = [generate(s, step=step) for s in SEEDS]
    assert situations == [generate(s, step=step) for s in SEEDS]
    assert situations == [generate(s, x.fault, step, x.product) for s, x in zip(SEEDS, situations)]
    assert {s.fault for s in situations} == set(faults_in(step)) and len({s.product for s in situations}) == 6
    assert generate(3, step=step, product="steel-plate").product == "steel-plate"


def test_the_names_are_new_and_belong_to_one_step():
    names = [f for faults in FROM_NOTHING.values() for f in faults]
    others = {*NAMES, *ASSEMBLERS, *faults_in(4)}
    assert len(names) == len(set(names)) and not others & set(names) and set(names) < set(DESCRIPTION)
    for step, fault in CASES:
        with pytest.raises(ValueError, match="no fault"):
            generate(1, fault, step - 1)
    with pytest.raises(ValueError, match="no product"):
        generate(1, step=6, product="wood")


@pytest.mark.parametrize("fault", GONE)
def test_parts_next_to_each_other_are_missing(fault):
    kinds = Counter()
    for seed in SEEDS:
        s = generate(seed, fault, L2[1])
        gone = [i for i, p in enumerate(s.chain) if (p.x, p.y) in s.changes.remove]
        assert gone == list(range(gone[0], gone[0] + GONE[fault])) and gone[-1] < len(s.chain) - 1
        assert len(left(s)) >= 2, "something besides the chest"
        names = {s.chain[i].name for i in gone}
        assert names != {"transport-belt"}, "that is belt_gap of L1"
        kinds.update(names)
        assert not s.scenery and not s.changes.obstacles
    assert set(kinds) == {"burner-mining-drill", "transport-belt", "burner-inserter", "stone-furnace"}
    assert min(kinds.values()) > 20


def test_only_the_drill_or_only_the_chest_stays():
    for seed in SEEDS:
        plain = generate(seed, "no_fault", 1)
        chest = generate(seed, "only_chest", L2[3])
        assert (chest.chain, chest.ore, chest.product) == (plain.chain, plain.ore, plain.product)
        assert left(chest) == [chest.chain[-1]]
        drill = generate(seed, "only_drill", L2[2])
        assert left(drill) == [drill.chain[0], drill.chain[-1]] and len(drill.chain) > 2, "something is missing"
        assert drill.product == plain.product
        for s in (chest, drill):
            assert s.warm_ticks == 0 and not s.scenery and not s.changes.obstacles


@pytest.mark.parametrize("fault", OBSTACLES)
def test_an_obstacle_is_in_the_way_and_there_is_room_for_mistakes(fault):
    for seed in SEEDS:
        s = generate(seed, fault, L2[4])
        covered = {t for o in s.changes.obstacles for t in o.tiles()}
        kinds = {o.kind for o in s.changes.obstacles}
        assert kinds == {"tree" if "tree" in fault else "water" if "water" in fault else "assembler"}
        assert left(s) == [s.chain[-1]] and covered & _tiles(s.chain)
        assert not covered & (_ore_tiles(s.ore) | {s.chest}) and all(0 <= n < SIZE for t in covered for n in t)


def test_every_chain_fits_in_the_actions():
    """Counted on the field of L1 that it was made from: every part, its coal and
    the way past the obstacle."""
    for step, fault in CASES:
        for seed in range(50):
            for product in (None, "steel-plate"):
                s = generate(seed, fault, step, product)
                covered = {t for o in s.changes.obstacles for t in o.tiles()}
                hit = tuple((p.x, p.y) for p in s.chain if (p.x, p.y) in covered)
                drawn = replace(s, changes=replace(s.changes, remove=hit))
                assert 2 <= actions_to_build(drawn) <= MAX_ACTIONS - SPARE


def test_actions_to_build():
    whole = generate(2, "no_fault", 1, "iron-plate")
    belts = sum(p.name == "transport-belt" for p in whole.chain)
    assert actions_to_build(whole) == belts + 2 * (len(whole.chain) - 1 - belts)
    coal = generate(2, "belt_gap", 1, "coal")
    belts = sum(p.name == "transport-belt" for p in coal.chain) - len(coal.changes.remove)
    assert actions_to_build(coal) == belts + 2 + 1, "the inserter takes its own coal"
    wide = generate(2, "water_wide", 2, "stone")
    belts = sum(p.name == "transport-belt" for p in wide.chain) - len(wide.changes.remove)
    assert actions_to_build(wide) == belts + 4 + len(wide.changes.keep_free)


@pytest.mark.parametrize("step, fault", CASES)
def test_nothing_works_and_the_script_builds_it(env, step, fault):
    for seed in range(3000, 3004):
        assert not play(env, "idle", fault, seed, step=step).success
        outcome = play(env, "script", fault, seed, step=step)
        assert outcome.success and outcome.waste == 0 and outcome.actions <= MAX_ACTIONS - SPARE, outcome
        assert outcome.decisions == outcome.actions + 1


@pytest.mark.parametrize("product", ["steel-plate", "stone-brick"])
@pytest.mark.parametrize("step", L2.values())
def test_the_script_builds_what_only_comes_on_request(env, step, product):
    outcome = play(env, "script", None, 3000, product, step)
    assert outcome.success and outcome.waste == 0 and outcome.product == product, outcome


@pytest.mark.parametrize("step", [L2[3], L2[4]])
def test_the_field_is_really_empty(env, step):
    """No item of an earlier life in the chest or on the ground, and all ore is there."""
    for seed in range(3100, 3104):
        observation = env.reset(seed, step=step)
        s = env.situation
        (chest,) = observation["state"]
        assert (chest["name"], chest["x"], chest["y"]) == ("wooden-chest", *s.chest) and not chest["contents"]
        assert not observation["ground_items"] and observation["at_start"] == [["wooden-chest", *s.chest]]
        assert {(o["x"], o["y"], o["amount"]) for o in observation["ores"]} == {(x, y, s.ore[0].amount) for x, y in _ore_tiles(s.ore)}


def built(env, observation):
    while (action := teacher.script(observation)).kind != "done":
        observation, *_ = env.step(action)
        assert observation["failed"] is None, action
    return observation["state"]


@pytest.mark.parametrize("seed, product", KOEN.items())
def test_the_script_builds_the_exercises_of_koen_by_his_rules(env, seed, product):
    """The drill wholly on ore (DEC-43), at most one bend, and no inserter between belts (DEC-39)."""
    observation = env.reset(seed, "only_chest", L2[3])
    assert env.situation.product == product
    ore = {(o["x"], o["y"]) for o in observation["ores"]}
    state = built(env, observation)
    (drill,) = [e for e in state if e["name"] == "burner-mining-drill"]
    assert {(drill["x"] + i, drill["y"] + j) for i in (0, 1) for j in (0, 1)} <= ore
    links = [(entity_at(state, *a), entity_at(state, *b)) for a, b in env.w.links()]
    belts = [(a, b) for a, b in links if a["name"] in BELTS and b["name"] in BELTS]
    assert sum(a["direction"] != b["direction"] for a, b in belts) <= 1
    assert not [b for a, b in links for c, d in links if b is c and b["name"] == "burner-inserter"
                and a["name"] in BELTS and d["name"] in BELTS]


def test_the_search_finds_the_cheapest_way_on_an_empty_field(env, monkeypatch):
    """The bound that makes it fast must not hide a better way."""
    views = [teacher.View(env.reset(s, fault, step)) for step, fault in CASES[2:4] for s in range(3200, 3208)]
    found = [teacher._best_way(v, MAX_ACTIONS).cost for v in views]

    class Nothing(dict):
        def get(self, key, default=None):
            return 0.0
    monkeypatch.setattr(teacher, "_at_least", lambda view: Nothing())
    assert found == pytest.approx([teacher._best_way(v, MAX_ACTIONS).cost for v in views])


@pytest.mark.parametrize("arguments, message", [
    (["--step", "1", "--first", "999990"], "only seeds below"), (["--step", "1", "--first", "-5"], "only seeds below"),
    (["--step", "2", "--faults", "only_chest"], "not in step 2"), (["--step", "5"], "invalid choice"),
    (["--step", "3", "--network", "nowhere.pt"], "is not a model")])
def test_the_command_line_refuses_what_is_not_for_measuring(arguments, message, capsys):
    with pytest.raises(SystemExit):
        build.main(["measure", *arguments])
    assert message in capsys.readouterr().err


def test_a_network_plays_too_and_sees_the_recipes(w, tmp_path):
    from learn.network import Network, Shape, save
    path = tmp_path / "untrained.pt"
    save(Network(Shape()), path)
    assert "steps" not in environment(w, ["script"]).reset(3000, step=L2[3])
    env = environment(w, ["script", str(path)])
    assert "steps" in env.reset(3000, step=L2[3])
    outcome = play(env, str(path), "only_chest", 3000, step=L2[3])
    assert not outcome.success and outcome.decisions > 0


def test_the_command_line_measures_a_step(monkeypatch, tmp_path):
    asked = {}
    monkeypatch.setattr(build, "measure", lambda *args, **where: asked.update(args=args, where=where) or [])
    build.main(["measure", "--step", "4", "--seeds", "7", "--first", "10", "--server", "mine", "35300", "28300", "9",
                "--out", str(tmp_path / "new" / "episodes.jsonl")])
    assert asked["args"] == (7, 2, 10, ["script", "random", "idle"], faults_in(9), None, 9)
    assert asked["where"] == dict(name="mine", game_port=35300, rcon_port=28300, core=9)
    assert (tmp_path / "new" / "episodes.jsonl").read_text() == ""
