"""Steps 3 to 5 of L1: the same jobs as before on grass, separate maps, and the
plan for extra training. No game needed."""

from contextlib import contextmanager
from itertools import cycle

import pytest

from learn import choose, collect, dagger, data, maps, seeds
from learn.evaluate import evaluate
from learn.play import Job, Played
from tasks.faults import faults_in, generate
from tasks.lands import maps_for

# What steps 1 and 2 played for F80, in this order.
STEP_2 = ["drill_turned", "belt_reversed", "inserter_turned", "coal_gone", "ore_gone", "chest_full", "belt_short",
          "no_inserter", "inserter_moved", "belt_gap", "tree_in_way", "water_between", "cliff_between", "water_wide",
          "cliff_wide", "no_fault"]
STEP_1 = [f for f in STEP_2 if f not in ("tree_in_way", "water_between", "cliff_between", "water_wide", "cliff_wide")]


class Lanes:
    """Remembers what it is asked to play."""

    def __init__(self):
        self.jobs: list[Job] = []

    def play(self, jobs, log=None):
        self.jobs += jobs
        yield from (Played(job, job.fault or "belt_gap", success=True) for job in jobs)


@pytest.mark.parametrize("step, old", [(1, STEP_1), (2, STEP_2)])
def test_steps_1_and_2_play_what_they_always_played(step, old, tmp_path, monkeypatch):
    assert faults_in(step) == old
    playing = Lanes()
    evaluate(playing, ["script"], step, seeds.test_of(step), 3, faults_in(step), 5)
    assert playing.jobs == [Job("script", 4_000_000 + i, step, fault, disturb=0 if fault == "no_fault" else 5)
                            for i, fault in zip(range(3 * len(old)), cycle(old))]

    @contextmanager
    def lanes(n):
        yield playing

    monkeypatch.setattr(data, "RUNS", tmp_path)
    monkeypatch.setattr(collect, "lanes", lanes)
    for without in ([], ["chest_full"]):
        playing.jobs.clear()
        collect.collect(f"without{len(without)}", step, {"train": 50}, 1, without)
        dagger.corrected(playing, tmp_path / "a.pt", tmp_path / "b.jsonl.gz", step, 7, 50, without)
        assert [j.seed for j in playing.jobs] == [s for first in (1_000_000, 2_000_007) for s in range(first, first + 50)
                                                  if generate(s, step=step).fault not in without]
        assert {j.fault for j in playing.jobs} == {None}


def test_the_maps_to_train_choose_and_test_on_are_separate():
    parts = {name: {maps_for(s) for r in ranges for s in (r.start, r.stop - 1)} for name, ranges in {
        "train": (seeds.TRAIN, seeds.DAGGER), "validation": (seeds.VALIDATION,),
        "test": (seeds.TEST_REAL, seeds.TEST_PAIRS)}.items()}
    assert all(len(found) == 1 for found in parts.values())
    train, validation, test = (set(next(iter(found))) for found in parts.values())
    assert not train & validation and not (train | validation) & test


def test_the_test_seeds_of_steps_3_and_4_were_never_used():
    assert not {*range(4_000_000, 4_006_800)} & {*seeds.TEST_REAL, *seeds.TEST_PAIRS}
    assert len(seeds.test_of(3)) >= 300 * len(faults_in(3)) and len(seeds.test_of(4)) >= 100 * len(faults_in(4))
    for step in (3, 4):
        assert generate(seeds.test_of(step)[0], step=step).cut.number in range(4001, 4061)


def test_the_episodes_of_one_seed():
    assert maps.Plan().played() == (16_000, 11 * 60 * 32) and maps.Plan().hours() < 3


def test_no_training_seed_is_used_twice():
    """The base used 60 000 for its DAgger, the training of F83 was planned on 54 000."""
    assert maps.FIRST >= 60_000 + 3 * 3 * 6_000


def test_following_choosing_and_measuring_use_other_validation_seeds():
    plan = maps.Plan()
    most = max(len(faults_in(s)) for s in maps.STEPS.values())
    assert plan.validation <= 2_000 and 2_000 + 60 * most <= choose.FIRST
    assert choose.FIRST + plan.check * most <= len(seeds.VALIDATION)


@pytest.fixture
def plan(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "RUNS", tmp_path)
    plan = maps.Plan(base=tmp_path / "l1", rounds=2, grass=10, real=20, assemblers=30, steps=8, check=1, validation=3)
    for name in ("validation.jsonl.gz", "train.jsonl.gz", "seed1/best.pt", "seed1/dagger1/train.jsonl.gz"):
        path = plan.base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("base")
    return plan


def test_a_seed_learns_from_grass_real_maps_and_assemblers(plan, tmp_path, monkeypatch):
    """And goes on where it stopped."""
    calls, playing = [], Lanes()

    class Group(list):
        pass

    def train(samples, validation, out, seed, steps, rate, start, gpu_share, groups):
        calls.append(([str(p.relative_to(tmp_path).as_posix()) for p in samples], groups, start.parent.name, steps))
        assert [p.parent.name for p in validation] == ["l1", "l1-assemblers"]
        (out / "step8.pt").write_text(out.name)
        return [out / "step8.pt"]

    def take_last(playing, candidates, out, faults, count, floor):
        assert faults == {s: faults_in(s) for s in (2, 3, 5)} and floor == candidates[0] == plan.start(1)
        assert [c.parent.name for c in candidates] == (
            ["seed1", "round1"] if out.name == "round1" else ["seed1", "round1", "round2"])
        (out / "best.pt").write_text(candidates[-1].read_text())

    @contextmanager
    def lanes(n):
        yield playing

    monkeypatch.setattr(data, "load", Group)
    monkeypatch.setattr(data, "together", lambda groups: [p for g in groups for p in g])
    for name, fake in (("train", train), ("choose", take_last), ("lanes", lanes)):
        monkeypatch.setattr(maps, name, fake)
    best = maps.run(plan, 1)
    assert best == tmp_path / "l1-assemblers" / "seed1" / "best.pt" and best.read_text() == "round2"
    old = ["l1/train.jsonl.gz", "l1/seed1/dagger1/train.jsonl.gz"]
    one, two, three = ([f"l1-assemblers/seed1/round{n}/{part}.jsonl.gz" for n in (1, 2)] for part in maps.STEPS)
    assert calls == [([*old, one[0], two[0], three[0]], [3, 1, 1], "seed1", 8),
                     ([*old, *one, *two, *three], [4, 2, 2], "round1", 8)]
    played = [j for j in playing.jobs if j.player != "noise"]
    assert [j.step for j in played] == ([2] * 10 + [3] * 20 + [5] * 30) * 2
    assert [j.seed for j in played] == list(range(2_120_120, 2_120_240))  # seed 0 had the 120 before
    followed = [j for j in playing.jobs if j.player == "noise"]
    assert all(j.seed in seeds.VALIDATION for j in followed) and [j.step for j in followed] == [3] * 3 + [5] * 3
    calls.clear(), playing.jobs.clear()
    maps.run(plan, 1)
    assert not calls and not playing.jobs


def test_only_a_finished_training_is_skipped(tmp_path):
    assert maps.trained(tmp_path, 1000) == []
    for n in (1000, 875):
        (tmp_path / f"step{n}.pt").touch()
    log = tmp_path / "log.jsonl"
    log.write_text('{"step": 500, "seconds": 1}\n')
    assert maps.trained(tmp_path, 1000) == []
    log.write_text('{"step": 500, "seconds": 1}\n{"step": 1000, "seconds": 2}\n')
    assert [p.name for p in maps.trained(tmp_path, 1000)] == ["step875.pt", "step1000.pt"]


def test_what_is_missing_shows_before_it_starts(plan, monkeypatch):
    maps.check(plan, [1])
    with pytest.raises(SystemExit, match="seed0.*is missing"):
        maps.check(plan, [0, 1])

    def broken(number):
        if number == 1011:
            raise IndexError("out of bounds")
    broken.cache_clear = lambda: None
    monkeypatch.setattr(maps, "load", broken)
    with pytest.raises(SystemExit, match="map 1011: out of bounds"):
        maps.check(plan, [1])


def test_step_5_has_test_seeds_of_its_own():
    used = {*seeds.TEST, *seeds.TEST_REAL, *seeds.TEST_PAIRS}
    assert not used & {*seeds.test_of(5)} and len(seeds.test_of(5)) >= 300 * len(faults_in(5))
    assert set(faults_in(5)) <= set(collect.EVERY_FAULT) and len(set(collect.EVERY_FAULT)) == len(collect.EVERY_FAULT)
