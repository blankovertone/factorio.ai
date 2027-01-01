"""Step 5: assemblers of somebody else in the way, on the grass field."""

import hashlib
import json
from collections import Counter

import pytest
from test_real import few_maps  # noqa: F401  (a fixture: steps 3 and 4 on six maps)

from tasks.episode import MAX_ACTIONS, Action
from tasks.faults import (ASSEMBLERS, DESCRIPTION, LONGEST_WAY, MARGIN, NAMES, SIZE, _tiles, faults_in, generate)
from tasks.measure import play
from tasks.parts import STEP, UNDERGROUND_REACH

SEEDS = range(200)


@pytest.mark.parametrize("step, expected", [(1, "8dd94089bdd698c1"), (2, "30e51e14632bf0a9"),
                                            (3, "b0c2a8ed120e334a"), (4, "9fe3222264ac9aea"),
                                            (5, "65b4830493c8a4c2")])
def test_the_other_steps_stay_as_they_were(step, expected):
    """1 and 2 as before step 5 existed (d100229), 3 and 4 as since DEC-38,
    5 as before L2 existed (d44b57b)."""
    h = hashlib.sha256()
    for seed in range(200):
        for fault in (None, *faults_in(step)) if seed % 50 == 0 else (None,):
            s = generate(seed, fault, step)
            h.update(repr((s, s.cut)).encode())
    assert h.hexdigest()[:16] == expected


def test_which_faults_there_are():
    assert faults_in(5) == [*ASSEMBLERS, "no_fault"] and not set(ASSEMBLERS) & set(NAMES)
    assert set(ASSEMBLERS) < set(DESCRIPTION)
    situations = [generate(s, step=5) for s in SEEDS]
    assert situations == [generate(s, step=5) for s in SEEDS]
    assert {s.fault for s in situations} == set(faults_in(5)) and len({s.product for s in situations}) == 6
    for fault in ASSEMBLERS:
        for step in (1, 2, 3, 4):
            with pytest.raises(ValueError, match="no fault"):
                generate(1, fault, step)
    with pytest.raises(ValueError, match="no fault"):
        generate(1, "belt_gap", 5)


def _of(s):
    return [o for o in (*s.changes.obstacles, *s.scenery) if o.kind == "assembler"]


@pytest.mark.parametrize("fault", faults_in(5))
def test_assemblers_stand_beside_each_other_and_in_the_field(fault):
    for seed in SEEDS:
        s = generate(seed, fault, 5)
        tiles = [t for o in _of(s) for t in o.tiles()]
        assert len(tiles) == len(set(tiles)) == 9 * len(_of(s)) > 0
        assert all(0 <= n < SIZE for t in tiles for n in t)
        working = _tiles(s.chain) - set(s.changes.remove)
        ore = {(x, y) for o in s.ore for x in range(o.x, o.x + o.w) for y in range(o.y, o.y + o.h)}
        assert not set(tiles) & (working | ore | {t for o in s.scenery if o.kind != "assembler" for t in o.tiles()})


def test_one_and_two_in_a_row():
    for fault, wide in (("assembler_between", 3), ("assembler_row", 6)):
        aside = set()
        for seed in SEEDS:
            s = generate(seed, fault, 5)
            assert len(s.changes.remove) == wide and len(s.changes.obstacles) == wide // 3
            belt = next(p for p in s.chain if (p.x, p.y) == s.changes.remove[0])
            across = 0 if STEP[belt.direction][1] else 1
            aside.add((belt.x, belt.y)[across] - min(s.changes.obstacles[0].tiles())[across])
        assert aside == {0, 1, 2}


def test_staggered_ones_are_irregular_and_leave_a_way():
    numbers, shapes, wide = Counter(), set(), Counter()
    for seed in SEEDS:
        s = generate(seed, "assembler_group", 5)
        covered = {t for o in s.changes.obstacles for t in o.tiles()}
        xs, ys = zip(*covered)
        assert len(covered) < (max(xs) - min(xs) + 1) * (max(ys) - min(ys) + 1), "no rectangle"
        assert not set(s.changes.keep_free) & (covered | _tiles(s.chain)) and 0 < len(s.changes.keep_free) <= LONGEST_WAY
        numbers[len(s.changes.obstacles)] += 1
        wide[len(s.changes.remove) >= UNDERGROUND_REACH] += 1
        shapes.add(frozenset((x - min(xs), y - min(ys)) for x, y in covered))
    assert set(numbers) == {2, 3, 4} and min(numbers.values()) > 20
    assert min(wide.values()) > 20 and len(shapes) > 50


def test_without_a_fault_they_stand_close():
    for seed in SEEDS:
        s = generate(seed, "no_fault", 5)
        assert 1 <= len(_of(s)) <= 3 and not s.changes.obstacles and not s.changes.remove
        chain = _tiles(s.chain)
        for o in _of(s):
            assert min(max(abs(x - a), abs(y - b)) for x, y in o.tiles() for a, b in chain) <= MARGIN


@pytest.mark.parametrize("fault", faults_in(5))
def test_the_fault_is_real_and_the_script_repairs_it(env, fault):
    for seed in range(3000, 3004):
        assert play(env, "idle", fault, seed, step=5).success == (fault == "no_fault")
        outcome = play(env, "script", fault, seed, step=5)
        assert outcome.success and outcome.waste == 0 and outcome.actions < MAX_ACTIONS, outcome


def test_a_player_sees_only_that_nothing_can_stand_there(env):
    observation = env.reset(3000, "assembler_row", 5)
    covered = {t for o in _of(env.situation) for t in o.tiles()}
    assert all(observation["blocked"][y][x] == "1" and observation["ground"][y][x] not in "T~C" for x, y in covered)
    assert "assembl" not in json.dumps(observation)
    x, y = min(covered)
    for action in (Action("remove", x, y), Action("fill", x, y)):
        observation, *_ = env.step(action)
        assert observation["failed"] == {"remove": "not yours", "fill": "empty"}[action.kind]
