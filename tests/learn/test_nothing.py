"""The plan for learning task 2: its seeds, what every round learns from, and how
the best model is chosen. No game needed."""

import gzip
import json
from contextlib import contextmanager
from pathlib import Path

import pytest

from learn import choose, collect, data, evaluate, maps, nothing, relabel, seeds
from learn.play import Job, Played
from tasks.faults import L2, RIGHT_AS_IS, faults_in, generate


class Lanes:
    """Remembers what it is asked to play."""

    def __init__(self):
        self.jobs: list[Job] = []

    def play(self, jobs, log=None):
        self.jobs += jobs
        yield from (Played(job, job.fault or "x", success=True) for job in jobs)


def test_learning_task_2_has_seeds_of_its_own():
    own = [seeds.L2_TRAIN, seeds.L2_DAGGER, seeds.L2_VALIDATION, *seeds.L2_TEST.values()]
    others = [range(1_000_000), seeds.TRAIN, seeds.KOEN, seeds.VALIDATION, seeds.TEST, seeds.TEST_REAL, seeds.TEST_PAIRS,
              seeds.TEST_ASSEMBLERS, *seeds.EXAM.values()]
    every = sorted([*own, *others], key=lambda r: r.start)
    assert all(a.stop <= b.start for a, b in zip(every, every[1:]))
    # Real maps of L1 are played on them too: those must be maps to train on.
    assert all(1_000_000 <= r.start and r.stop <= 3_000_000 for r in (seeds.L2_TRAIN, seeds.L2_DAGGER))
    assert set(seeds.L2_TEST) == set(L2.values()) == set(nothing.L2_STEPS.values())


def test_a_step_never_gets_the_test_seeds_of_another():
    found = [seeds.test_of(step) for step in range(2, 10)]
    assert len({r.start for r in found}) == len(found) and seeds.test_of(1) == seeds.test_of(2) == seeds.TEST
    for step in (0, 10, 42):
        with pytest.raises(KeyError):
            seeds.test_of(step)
    assert all(seeds.validation_of(s) == (seeds.L2_VALIDATION if s > 5 else seeds.VALIDATION) for s in range(1, 10))
    assert all(len(seeds.test_of(step)) >= 1_000 * len(faults_in(step)) for step in L2.values())


def test_every_seed_and_round_has_a_window_and_l1_keeps_out():
    plan = nothing.Plan(Path("x"), rounds=3)
    windows = [plan.window(seed, n) for seed in range(3) for n in (1, 2, 3)]
    assert all(a.stop <= b.start for a, b in zip(windows, windows[1:])) and windows[-1].stop <= seeds.KOEN.start
    assert sum(plan.played.values()) <= nothing.WINDOW
    with pytest.raises(ValueError, match="at most 3 rounds"):
        plan.window(0, 4)
    with pytest.raises(ValueError, match="do not fit"):
        plan.window(4, 1)
    with pytest.raises(ValueError, match="for learning task 2"):
        maps.Plan(old=("x",), first=600_000).window(0, 1)
    parts = plan.seeds(0, 1)
    assert len({s for which in parts.values() for s in which}) == sum(plan.played.values())


def test_following_and_choosing_use_other_validation_seeds():
    plan = nothing.Plan(Path("x"))
    assert plan.validation * len(nothing.L2_STEPS) <= choose.FIRST
    assert choose.FIRST + max(n * len(faults_in(s)) for s, n in plan.counts().items()) <= len(seeds.L2_VALIDATION)


def test_about_three_hours_for_one_seed():
    hours = sum(nothing.Plan(Path("x")).minutes().values()) / 60
    assert 2.5 < hours < 3.3
    assert sum(nothing.Plan(Path("x"), servers=3).minutes().values()) / 60 > hours + 0.5


@pytest.fixture
def plan(tmp_path, monkeypatch):
    """A base like l1-rules: new answers to the games of two older runs, and a round of its own."""
    monkeypatch.setattr(data, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(nothing, "load_network", lambda path, device: None)
    monkeypatch.setattr(maps, "check_maps", lambda: None)
    base = tmp_path / "other" / "l1-rules"
    for name in ("relabelled/l1/train", "relabelled/l1/validation", "relabelled/l1/seed0/dagger1/train", "relabelled/l1/seed1/dagger1/train",
                 "relabelled/more/seed1/round1/real", "relabelled/more/validation", "seed1/round1/grass", "seed1/round1/real",
                 "seed1/round1/assemblers"):
        path = base / f"{name}.jsonl.gz"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)
    (base / "seed1" / "best.pt").write_text("base")
    return nothing.Plan(base, shown=dict(parts=4, drill=5, chest=6, obstacles=7), rounds=2, steps=8, validation=2, device="cpu",
                        played=dict(grass=1, real=2, assemblers=3, parts=4, drill=5, chest=6, obstacles=7), check=1, check_building=3, check_obstacles=2)


def test_it_shows_plays_and_learns_with_l1_in_between(plan, tmp_path, monkeypatch):
    """And goes on where it stopped."""
    learned, chosen, playing = [], [], Lanes()

    class Group(list):
        pass

    def load(files, caches):
        assert caches == data.RUNS / "l2" / "encoded", "nothing is written in the base"
        return Group(files)

    def name(path):
        return path.relative_to(plan.base if path.is_relative_to(plan.base) else data.RUNS / "l2").as_posix().removesuffix(".jsonl.gz")

    def train(samples, validation, out, seed, steps, rate, start, gpu_share, groups, device):
        learned.append((out.name, [name(p) for p in samples], groups, start.parent.name))
        assert [name(p) for p in validation] == ["relabelled/l1/validation", "relabelled/more/validation", "validation"]
        out.mkdir(parents=True, exist_ok=True)
        for n in (5, 6, 7, 8):
            (out / f"step{n}.pt").write_text(f"{out.name} step{n}")
        return [out / f"step{n}.pt" for n in (5, 6, 7, 8)]

    def take_last(playing, candidates, out, faults, count, floor, floor_can_win, by, also):
        assert not floor_can_win, "it builds no plates"
        chosen.append([f"{c.parent.name}/{c.name}" for c in candidates])
        assert faults == {s: faults_in(s) for s in (2, 3, 5, 6, 7, 8, 9)} and floor == candidates[0] == plan.start(1)
        assert count == {2: 1, 3: 1, 5: 1, 6: 1, 7: 3, 8: 3, 9: 2} and {*by} == {6, 7, 8, 9}
        (out / "best.pt").write_text(candidates[-1].read_text())

    @contextmanager
    def lanes(n):
        yield playing

    monkeypatch.setattr(data, "load", load)
    monkeypatch.setattr(data, "together", lambda groups: [p for g in groups for p in g])
    for name_, fake in (("train", train), ("choose", take_last), ("lanes", lanes)):
        monkeypatch.setattr(nothing, name_, fake)
    monkeypatch.setattr(maps, "lanes", lanes)
    nothing.check(plan, [1])
    assert nothing.run(plan, 1).read_text() == "round2 step8"

    l1 = [["relabelled/l1/train", "relabelled/l1/seed1/dagger1/train"], [], []]
    l1[0].insert(0, "seed1/round1/grass"), l1[1].extend(["seed1/round1/real", "relabelled/more/seed1/round1/real"]), l1[2].append("seed1/round1/assemblers")
    expected = [[*l1, ["parts"], ["drill"], ["chest"], ["obstacles"]]]
    for n in (1, 2):
        expected.append([files + [f"seed1/round{n}/{part}"] for files, part in zip(expected[-1], nothing.STEPS, strict=True)])
    assert learned == [(f"round{n}", [p for g in groups for p in g], [len(g) for g in groups], start)
                       for n, (groups, start) in enumerate(zip(expected, ("seed1", "round0", "round1"), strict=True))]
    # What it learned from the script alone never plays to be chosen; what won round 1 does.
    assert chosen == [["seed1/best.pt", "round1/step7.pt", "round1/step8.pt"],
                      ["seed1/best.pt", "round1/best.pt", "round2/step7.pt", "round2/step8.pt"]]

    script = [j for j in playing.jobs if j.player == "noise"]
    assert [j.step for j in script] == [6] * 4 + [7] * 5 + [8] * 6 + [9] * 7 + [6, 6, 7, 7, 8, 8, 9, 9]
    assert all(j.seed in seeds.L2_TRAIN for j in script[:22]) and all(j.seed in seeds.L2_VALIDATION for j in script[22:])
    played = [j for j in playing.jobs if j.player != "noise"]
    assert [j.step for j in played] == ([2] + [3] * 2 + [5] * 3 + [6] * 4 + [7] * 5 + [8] * 6 + [9] * 7) * 2
    assert all(j.seed in seeds.L2_DAGGER for j in played) and len({j.seed for j in played}) == len(played)
    assert not any(j.test or j.product for j in playing.jobs) and all(j.keep for j in playing.jobs)

    learned.clear(), chosen.clear(), playing.jobs.clear()
    nothing.run(plan, 1)
    assert not learned and not chosen and not playing.jobs


def test_what_is_missing_shows_before_it_starts(plan):
    with pytest.raises(SystemExit, match="seed2.*is missing"):
        nothing.check(plan, [1, 2])
    (plan.base / "seed1" / "round1" / "assemblers.jsonl.gz").unlink()
    with pytest.raises(SystemExit, match="L1 to go on with for assemblers"):
        nothing.check(plan, [1])


def test_it_tells_when_l1_has_the_answers_of_another_script(plan):
    files = [p for found in plan.l1_files(1).values() for p in found if "relabelled" in p.parts]
    for p, script in zip(files, (relabel.SCRIPT, "old", "old"), strict=True):
        relabel.about_file(p).write_text(json.dumps({"script": script}))
    assert nothing.answers_of_before(plan, [1]) == sorted(files[1:])


def test_the_plan_tells_what_it_would_do(plan, capsys):
    nothing.describe(plan, [1])
    nothing.estimate(plan, [1])
    text = capsys.readouterr().out
    for part in ("once for all seeds: parts 4, drill 5, chest 6, obstacles 7", "grass of L1: 3 files", "round 0: 8 steps",
                 "round 2: plays grass 1, real 2, assemblers 3, parts 4, drill 5, chest 6, obstacles 7, from seeds 2720000 on", "hours, done around"):
        assert part in text, part
    assert not (data.RUNS / "l2").exists()


def test_the_best_at_building_wins_unless_it_forgets_l1(tmp_path, capsys):
    """base: all of L1 and nothing of L2. good: most of both. forgets: all of L2, and it lost a fault of L1."""
    models = [tmp_path / f"{n}.pt" for n in ("base", "good", "forgets")]
    for m in models:
        m.write_text(m.stem)
    wins = {"base": (20, 20, 0), "good": (19, 20, 15), "forgets": (20, 10, 20)}

    class Playing:
        def play(self, jobs, log):
            seen = {}
            for job in jobs:
                key = job.player, job.step, job.fault
                seen[key] = seen.get(key, 0) + 1
                gap, ore, chest = wins[Path(job.player).stem]
                yield Played(job, job.fault, success=seen[key] <= {"belt_gap": gap, "ore_gone": ore}.get(job.fault, chest))

    faults = {2: ["belt_gap", "ore_gone"], 8: ["only_chest"]}
    best = choose.choose(Playing(), models, tmp_path, faults, {2: 20, 8: 20}, models[0], by=[8], also=evaluate.kind_of)
    text = capsys.readouterr().out
    assert best.read_text() == "good" and "step 2 ore_gone 10 of 20" in text
    assert "no furnace needed" in text and ", furnace needed" in text.replace(": furnace", ", furnace")
    told = json.loads((tmp_path / "choice.json").read_text())
    assert told["won"][str(models[2])] == {"step 2 belt_gap": 20, "step 2 ore_gone": 10, "step 8 only_chest": 20}
    assert told["scores"][str(models[1])][0] == 0.75
    jobs = [json.loads(line) for line in (tmp_path / "choice_step8.jsonl").read_text().splitlines()]
    assert all(j["seed"] in seeds.L2_VALIDATION for j in jobs)


def test_when_all_forget_too_much_the_best_builder_is_taken_with_a_warning(tmp_path, capsys):
    models = [tmp_path / f"{n}.pt" for n in ("base", "some", "most")]
    for m in models:
        m.write_text(m.stem)

    class Playing:
        def play(self, jobs, log):
            for i, job in enumerate(jobs):
                builds = {"base": 0, "some": 0.3, "most": 0.8}[Path(job.player).stem]
                yield Played(job, job.fault, success=Path(job.player).stem == "base" if job.step == 2 else i / len(jobs) < builds)

    best = choose.choose(Playing(), models, tmp_path, {2: ["belt_gap"], 8: ["only_chest"]}, 20, models[0], False, by=[8])
    assert best.read_text() == "most" and "WARNING" in capsys.readouterr().out
    assert json.loads((tmp_path / "choice.json").read_text())["below_floor"]


def test_the_table_tells_plates_apart(tmp_path):
    job = [Job("script", s, 8, "only_chest") for s in range(10)]
    plates = [generate(j.seed, j.fault, j.step).product.endswith("-plate") for j in job]
    assert 0 < sum(plates) < 10
    lines = evaluate.table([Played(j, "only_chest", success=p, useless=0) for j, p in zip(job, plates)], ["script"]).splitlines()
    assert [" ".join(line.split()) for line in lines[1:5]] == [
        f"only_chest {sum(plates)}/10", f"no furnace needed 0/{10 - sum(plates)}", f"furnace needed {sum(plates)}/{sum(plates)}", f"all {sum(plates)}/10"]
    l1 = evaluate.table([Played(Job("script", 1, 2, "belt_gap"), "belt_gap", success=True, useless=0)], ["script"])
    assert "furnace" not in l1


def test_the_new_names_are_known_everywhere():
    assert {f for s in L2.values() for f in faults_in(s)} <= set(collect.EVERY_FAULT)
    assert len(set(collect.EVERY_FAULT)) == len(collect.EVERY_FAULT) and not {*RIGHT_AS_IS} & {f for s in L2.values() for f in faults_in(s)}
    assert set(nothing.L2_STEPS) < set(relabel.PARTS)


def test_encoded_games_of_another_run_are_kept_apart(tmp_path, monkeypatch):
    path = tmp_path / "base" / "train.jsonl.gz"
    path.parent.mkdir()
    with gzip.open(path, "wt") as f:
        f.write("{}\n")
    monkeypatch.setattr(data, "_spread", lambda work, path: iter([tuple(data.np.zeros(1) for _ in range(6))]))
    data.load([path], tmp_path / "mine")
    assert [p.name for p in path.parent.iterdir()] == ["train.jsonl.gz"] and len(list((tmp_path / "mine").glob("train-*.npz"))) == 1
