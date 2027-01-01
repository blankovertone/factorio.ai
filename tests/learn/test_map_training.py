"""Steps 3 to 5 of L1: the same jobs as before on grass, separate maps, and the
plan for extra training. No game needed."""

import json
from contextlib import contextmanager
from itertools import cycle

import pytest

from learn import choose, collect, dagger, data, maps, relabel, seeds
from learn.evaluate import evaluate
from learn.play import Job, Played
from tasks.faults import RIGHT_AS_IS, faults_in, generate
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
    assert playing.jobs == [Job("script", 4_000_000 + i, step, fault, disturb=0 if fault in RIGHT_AS_IS else 5)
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

    def take_last(playing, candidates, out, faults, count, floor, floor_can_win):
        assert floor_can_win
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


# --- after a change of the script -------------------------------------------------

@pytest.fixture
def again(tmp_path, monkeypatch):
    """Seed 0 was trained around assemblers before, seed 1 was not."""
    runs, old = tmp_path / "runs", tmp_path / "old"
    monkeypatch.setattr(data, "RUNS", runs)
    monkeypatch.setattr(maps, "load_network", lambda path, device: None)
    monkeypatch.setattr(maps, "WINDOW", 600)
    monkeypatch.setattr(maps, "TRY", 300)
    for name in ("l1/seed0", "l1/seed1", "more/seed0"):
        (old / name).mkdir(parents=True)
        (old / name / "best.pt").write_text(name)
    plan = maps.Plan(name="new", old=(old / "l1", old / "more"), rounds=2, grass=10, real=20, assemblers=30, steps=8,
                     check=1, wide=0.5)
    steps = {"l1/train": 2, "l1/validation": 2, "l1/seed0/dagger1/train": 2, "l1/seed1/dagger1/train": 2, "more/validation": 5,
             **{f"more/seed0/round1/{part}": step for part, step in maps.STEPS.items()}}
    for name, step in steps.items():
        source, target = (top / f"{name}.jsonl.gz" for top in (old, runs / "new" / relabel.DIRECTORY))
        for path in (source, target):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name)
        about = relabel._origin(source) | {"steps": {str(step): 5}, "situations": 5, "seeds": [2_000_000, 2_130_000]}
        relabel.about_file(target).write_text(json.dumps(about))
    return plan


def test_a_seed_first_learns_the_new_answers_and_then_plays(again, monkeypatch):
    calls, playing = [], Lanes()
    top = data.RUNS / "new"

    class Group(list):
        pass

    def train(samples, validation, out, seed, steps, rate, start, gpu_share, groups):
        calls.append((out.name, [p.relative_to(top).as_posix().removesuffix(".jsonl.gz") for p in samples], groups, start.read_text()))
        assert [p.relative_to(top / relabel.DIRECTORY).parent.name for p in validation] == ["l1", "more"]
        out.mkdir(parents=True, exist_ok=True)
        for n in (7, 8):
            (out / f"step{n}.pt").write_text(f"{out.name} step{n}")
        return [out / "step7.pt", out / "step8.pt"]

    def take_last(playing, candidates, out, faults, count, floor, floor_can_win):
        assert floor == candidates[0] == again.start(seed) and not floor_can_win
        (out / "best.pt").write_text(candidates[-1].read_text())

    @contextmanager
    def lanes(n):
        yield playing

    monkeypatch.setattr(data, "load", Group)
    monkeypatch.setattr(data, "together", lambda groups: [p for g in groups for p in g])
    for name, fake in (("train", train), ("choose", take_last), ("lanes", lanes)):
        monkeypatch.setattr(maps, name, fake)
    maps.check(again, [0, 1])
    new = "relabelled"
    grass = {0: [f"{new}/l1/train", f"{new}/l1/seed0/dagger1/train", f"{new}/more/seed0/round1/grass"],
             1: [f"{new}/l1/train", f"{new}/l1/seed1/dagger1/train"]}
    others = {0: [[f"{new}/more/seed0/round1/{part}"] for part in ("real", "assemblers")], 1: [[], []]}
    played = {}
    for seed, start in ((0, "more/seed0"), (1, "l1/seed1")):
        calls.clear(), playing.jobs.clear()
        assert maps.run(again, seed).read_text() == "round2 step8"
        expected = [[grass[seed], *others[seed]]]
        for n in (1, 2):
            expected.append([files + [f"seed{seed}/round{n}/{part}"] for files, part in zip(expected[-1], maps.STEPS, strict=True)])
        assert calls == [(f"round{n}", [p for g in groups for p in g], [len(g) for g in groups if g], began)
                         for n, (groups, began) in enumerate(zip(expected, (start, "round0 step8", "round1 step8"), strict=True))]
        # Nothing is played before it knows the new answers.
        assert {j.player for j in playing.jobs} == {str(top / f"seed{seed}" / f"round{n}" / "best.pt") for n in (0, 1)}
        assert [j.step for j in playing.jobs] == ([2] * 10 + [3] * 20 + [5] * 30) * 2
        played[seed] = [j.seed for j in playing.jobs]
        calls.clear(), playing.jobs.clear()
        maps.run(again, seed)
        assert not calls and not playing.jobs
    assert len({*played[0], *played[1]}) == 4 * 60 and min(played[0]) == 2_200_000
    assert all(s in seeds.DAGGER and s not in seeds.KOEN for s in played[0] + played[1])


@pytest.mark.parametrize("share", [0, 0.5, 1])
def test_the_share_of_wide_groups(share):
    which = range(2_500_000, 2_501_000)
    chosen = maps.with_wide(which, 40, share)
    assert len(set(chosen)) == 40 and set(chosen) <= set(which) and chosen == maps.with_wide(which, 40, share)
    wide = [s for s in chosen if generate(s, step=5).fault == "assembler_group" and len(generate(s, step=5).changes.remove) >= 6]
    assert len(wide) == 40 * share
    with pytest.raises(ValueError, match="too few"):
        maps.with_wide(which, 1_001, share)


def test_picking_changes_no_situation(tmp_path):
    """The job names only the seed, and that gives what it always gave."""
    playing = Lanes()
    chosen = maps.with_wide(range(2_500_000, 2_501_000), 20, 0.5)
    dagger.corrected(playing, tmp_path / "a.pt", tmp_path / "b.jsonl.gz", 5, 0, 20, [], chosen)
    assert playing.jobs == [Job(str(tmp_path / "a.pt"), s, 5, test=False, keep=True, disturb=s % 2 * choose.DISTURB) for s in chosen]


def test_every_window_is_separate_and_free():
    plan = maps.Plan(old=("x",), rounds=3, wide=0.5)
    windows = [plan.window(seed, n) for seed in range(3) for n in (1, 2, 3)]
    assert len({s for w in windows for s in (w[0], w[-1])}) == 18 and all(a.stop <= b.start for a, b in zip(windows, windows[1:]))
    # Behind all that maps.Plan() itself can play, and before the exercises of Koen.
    assert windows[0].start >= 2_000_000 + maps.FIRST + 3 * 2 * 8_000 and windows[-1].stop <= seeds.KOEN.start
    assert maps.Plan(old=("x",), rounds=1, grass=5).window(2, 1) == plan.window(2, 1)  # whatever else is asked
    with pytest.raises(ValueError, match="at most 3 rounds"):
        plan.window(0, 4)
    with pytest.raises(ValueError, match="exercises of Koen"):
        maps.Plan(old=("x",), first=880_000).window(0, 1)


def test_old_data_that_does_not_fit_is_refused(again):
    target = next(t for t in again.again([0]).values() if t.name == "real.jsonl.gz")
    about = relabel.about_file(target)
    good = about.read_text()
    about.write_text(good.replace('"3": 5', '"5": 5'))
    with pytest.raises(SystemExit, match="situations of steps 5, its name says 3"):
        maps.check(again, [0])
    about.write_text(good.replace("2130000", "2230000"))
    with pytest.raises(SystemExit, match="choose another --first"):
        maps.check(again, [0])
    about.write_text(good)
    with pytest.raises(SystemExit, match="seed2.*is missing"):
        maps.check(again, [0, 2])
    with pytest.raises(SystemExit, match="too small for 590 episodes"):
        maps.check(maps.Plan(**vars(again) | {"assemblers": 590, "grass": 5, "real": 5}), [0])
    relabel.about_file(target).unlink()
    target.unlink()
    assert list(maps.not_relabelled(again, [0]).values()) == [target] and not maps.not_relabelled(again, [1])


def test_the_plan_tells_data_seeds_steps_and_time(again, capsys, monkeypatch):
    maps.describe(again, [0, 1])
    text = capsys.readouterr().out
    for part in ("0 situations to do, 40 done before", "seed 1: starts from", "grass: 15 situations in 3 files", "assemblers: 0 situations in 0 files",
                 "round 0: 8 steps", "round 2: plays grass 10, real 20 and assemblers 30 (50% wide groups), all from seeds 2200600-2201199",
                 "all together about"):
        assert part in text, part
    assert not (data.RUNS / "new" / "seed0").exists()


def test_the_command_refuses_to_train_without_new_answers(again, monkeypatch):
    for target in again.again([1]).values():
        target.unlink(), relabel.about_file(target).unlink()
    monkeypatch.setattr("sys.argv", ["maps", "--name", "new", "--seeds", "1", "--old", *map(str, again.old)])
    monkeypatch.setattr(maps, "check", lambda *_: None)
    with pytest.raises(SystemExit, match="first run python -m learn.relabel --name new"):
        maps.main()

