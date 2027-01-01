"""The exam on products nobody trained on: played once, reported by group."""

import json

import pytest

from learn import data, evaluate, exam, report, seeds
from learn.play import NOISE, Job, Played, Players, play
from learn.recipes import RepairWithRecipes
from tasks.faults import NAMES, generate

FAULTS = [f for f in NAMES if f != "no_fault"]


def test_without_a_product_nothing_changes(w):
    env, players = RepairWithRecipes(w), Players()
    for seed in range(800, 806):
        job = Job(NOISE, seed, 2, test=False, keep=True)
        played = play(env, players.get(job), job)
        assert played.observations[0] == env.reset(seed, None, 2)
        assert played.observations[0]["assignment"]["product"] not in seeds.EXAM
        assert generate(seed, None, 2) == generate(seed)


def test_a_product_that_was_asked_for_is_what_is_played(w):
    env, players = RepairWithRecipes(w), Players()
    for product in seeds.EXAM:
        job = Job("script", 801, 2, "coal_gone", product=product, keep=True)
        played = play(env, players.get(job), job)
        assert played.success and played.useless == 0
        assert played.observations[0]["assignment"]["product"] == product


def test_exam_seeds_are_used_for_nothing_else():
    ranges = [*seeds.EXAM.values(), seeds.TRAIN, seeds.DAGGER, seeds.VALIDATION, seeds.TEST]
    for i, a in enumerate(ranges):
        assert not any(set(a) & set(b) for b in ranges[i + 1:])
    assert all(len(r) == 200 * len(NAMES) for r in seeds.EXAM.values())


def test_an_exam_product_cannot_become_training_data(tmp_path):
    episode = Played(Job(NOISE, 1, 2, product="steel-plate"), "belt_gap")
    with pytest.raises(ValueError, match="never trained on"):
        data.write(tmp_path / "x.jsonl.gz", [episode])


def test_the_groups():
    for product, furnaces in (("steel-plate", 2), ("stone-brick", 1)):
        found = {}
        for seed in range(300):
            for fault in FAULTS:
                found.setdefault(fault, set()).update(exam.groups(generate(seed, fault, 2, product)))
        assert generate(1, "no_fault", 2, product).product == product
        assert exam.groups(generate(1, "no_fault", 2, product)) == [exam.UNTOUCHED]
        for fault in ("inserter_turned", "inserter_moved", "no_inserter"):  # each stands beside a furnace
            assert found[fault] == {exam.AT}, fault
        assert found["chest_full"] == {exam.UNTOUCHED}  # a full chest is no fault (DEC-40)
        # The drill can be the one without coal, and is not a furnace.
        assert found["coal_gone"] == {exam.AWAY, exam.AT} | ({exam.HIDDEN} if furnaces == 2 else set())
        for fault in set(FAULTS) - {"inserter_turned", "inserter_moved", "no_inserter", "coal_gone", "chest_full"}:
            assert found[fault] == {exam.AWAY}, fault


def test_what_is_called_hidden_really_is(w):
    """And only that: every other machine without coal says so."""
    env, seen = RepairWithRecipes(w), set()
    for seed in range(40):
        s = generate(seed, "coal_gone", 1, "steel-plate")
        state = env.start(s)["state"]
        (x, y), = s.changes.remove
        status = next(e["status"] for e in state if (e["x"], e["y"]) == (x, y))
        assert (status != "no_fuel") == exam.is_hidden(s), (seed, status)
        seen.add(exam.is_hidden(s))
    assert seen == {True, False}


class Lanes:
    """The script wins everything, the network only what is not near a furnace."""

    def play(self, jobs, log):
        for job in jobs:
            s = generate(job.seed, job.fault, job.step, job.product)
            won = job.player == "script" or exam.AT not in exam.groups(s)
            yield Played(job, job.fault, success=won, reward=float(won), useless=0)


def test_the_report_keeps_products_and_groups_apart(tmp_path):
    lines = []
    model = tmp_path / "seed0" / "best.pt"
    model.parent.mkdir()
    model.write_bytes(b"weights")
    for product in seeds.EXAM:
        out = tmp_path / f"{product}.jsonl"
        played = evaluate.evaluate(Lanes(), ["script", str(model)], 2, seeds.EXAM[product], 40, list(NAMES),
                                   product=product, out=out)
        assert {e.job.product for e in played} == {product}
        lines += out.read_text(encoding="utf-8").splitlines()
    episodes = [json.loads(line) for line in lines]
    text = exam.report(episodes)
    steel, bricks = text.split("=== stone-brick ===")
    assert "=== steel-plate ===" in steel and exam.HIDDEN in steel and exam.HIDDEN not in bricks
    for part in (steel, bricks):
        row = {line.split(" | ")[0].strip(): line for line in part.splitlines() if " | " in line}
        assert "80/80" in row[exam.UNTOUCHED]  # no_fault and chest_full
        assert " 0/" in row[exam.AT]
        assert "all" not in row and "limit" not in part
    # Never mixed up with the result of L1.
    with pytest.raises(ValueError, match="learn.exam"):
        report.report(episodes, set())
    with pytest.raises(ValueError, match="learn.report"):
        exam.report([e | {"product": None} for e in episodes])
