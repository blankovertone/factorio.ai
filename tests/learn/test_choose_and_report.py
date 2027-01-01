"""Choosing a model, the whole way through the seeds, and the final report."""

import json
from collections import Counter
from contextlib import contextmanager

import pytest

from learn import choose, dagger, data, evaluate, report, seeds
from learn.play import Job, Played
from tasks.faults import RIGHT_AS_IS, NAMES, faults_in, generate


class Lanes:
    """Every player wins the given part of its episodes; no game needed."""

    def __init__(self, wins: dict[str, float]):
        self.wins, self.jobs = wins, []

    def play(self, jobs, log):
        self.jobs += jobs
        for i, job in enumerate(jobs):
            won = (i // len(self.wins)) % 10 < 10 * self.wins[job.player]
            yield Played(job, job.fault, success=won, reward=float(won), useless=0)


def test_the_best_player_is_chosen_on_disturbed_validation_seeds(tmp_path):
    models = [tmp_path / n for n in ("a.pt", "b.pt", "c.pt")]
    for m in models:
        m.write_text(m.name)
    lanes = Lanes(dict(zip(map(str, models), (0.5, 0.9, 0.9), strict=True)))
    best = choose.choose(lanes, models, tmp_path, {2: ["belt_gap", "no_fault"], 3: ["belt_gap"]}, 10)
    assert best.read_text() == "b.pt"  # at equal scores the first
    assert {(job.step, job.fault) for job in lanes.jobs} == {(2, "belt_gap"), (2, "no_fault"), (3, "belt_gap")}
    for job in lanes.jobs:
        assert job.seed in seeds.VALIDATION and job.seed not in seeds.TEST
        assert job.disturb == (0 if job.fault in RIGHT_AS_IS else choose.DISTURB)
    played = len(lanes.jobs)
    assert choose.choose(lanes, models, tmp_path, {2: ["belt_gap", "no_fault"], 3: ["belt_gap"]}, 10) == best
    assert len(lanes.jobs) == played  # after an interruption nothing is played twice


@pytest.mark.parametrize("lost, winner", [(3, "better.pt"), (4, "base.pt")])
def test_a_model_that_got_clearly_worse_at_one_fault_cannot_win(tmp_path, lost, winner):
    base, better = models = [tmp_path / "base.pt", tmp_path / "better.pt"]
    for m in models:
        m.write_text(m.name)

    class Playing:
        def play(self, jobs, log):
            seen = Counter()
            for job in jobs:
                n = seen[job.player, job.fault] = seen[job.player, job.fault] + 1
                # Of 60 seeds the base loses half the gaps and no ore; the other no gaps and a few with ore.
                won = n > (30 if job.fault == "belt_gap" else 0) if job.player == str(base) else \
                    job.fault == "belt_gap" or n > lost
                yield Played(job, job.fault, success=won)

    faults = {3: ["belt_gap", "ore_gone"]}
    assert choose.choose(Playing(), models, tmp_path, faults, 60, base).read_text() == winner
    (tmp_path / "choice_step3.jsonl").unlink()
    assert choose.choose(Playing(), models, tmp_path, faults, 60).read_text() == "better.pt"


@pytest.mark.parametrize("wins, winner, below", [((0.9, 0.9, 1.0), "c.pt", False), ((1.0, 0.5, 0.8), "c.pt", True)])
def test_a_network_that_plays_the_old_way_is_only_there_to_compare(tmp_path, wins, winner, below, capsys):
    models = [tmp_path / n for n in ("old.pt", "b.pt", "c.pt")]
    for m in models:
        m.write_text(m.name)
    lanes = Lanes(dict(zip(map(str, models), wins, strict=True)))
    best = choose.choose(lanes, models, tmp_path, {2: ["belt_gap"]}, 20, models[0], floor_can_win=False)
    assert best.read_text() == winner
    assert json.loads((tmp_path / "choice.json").read_text())["below_floor"] == below
    assert ("WARNING" in capsys.readouterr().out) == below


def test_a_seed_goes_through_every_stage_and_skips_what_is_finished(tmp_path, monkeypatch):
    """Which data every stage learns from, and what it starts with."""
    calls = []

    def train(samples, validation, out, seed, steps, rate, start, gpu_share):
        calls.append((out.name, [p.parent.name for p in samples], start and start.parent.name, steps))
        out.mkdir(parents=True, exist_ok=True)
        (out / "step9.pt").write_text(out.name)
        return [out / "step9.pt"]

    def corrected(playing, model, target, step, first, episodes, without):
        calls.append((f"play {model.parent.name}", first))
        target.parent.mkdir(parents=True)
        target.write_text("")

    def take_last(playing, candidates, out, *_):
        (out / "best.pt").write_text(candidates[-1].read_text())
        return out / "best.pt"

    @contextmanager
    def lanes(n):
        yield None

    monkeypatch.setattr(data, "RUNS", tmp_path)
    monkeypatch.setattr(data, "load", lambda files: files)
    for name, fake in (("train", train), ("corrected", corrected), ("choose", take_last), ("lanes", lanes)):
        monkeypatch.setattr(dagger, name, fake)
    plan = dagger.Plan("l1", 2, 2, 100, 15, 8, 5e-4, 1, [], 1, 0.6)
    best = dagger.run(plan, 1)
    assert best == tmp_path / "l1" / "seed1" / "best.pt" and best.read_text() == "dagger2"
    assert calls == [("imitation", ["l1"], None, 15), ("play imitation", 200),
                     ("dagger1", ["l1", "dagger1"], "imitation", 8), ("play dagger1", 300),
                     ("dagger2", ["l1", "dagger1", "dagger2"], "dagger1", 8)]
    calls.clear()
    dagger.run(plan, 1)
    assert not calls


def episodes(player: str, faults: dict[str, int], n: int = 20) -> list[dict]:
    """The first of the n episodes per fault succeed."""
    return [{"player": player, "fault": f, "seed": 100 * k + i, "step": 2, "success": i < won, "useless": 1,
             "reward": 0.9 if i < won else -0.4} for k, (f, won) in enumerate(faults.items()) for i in range(n)]


SCRIPT = episodes("script", {"belt_gap": 20, "ore_gone": 20, "no_fault": 20})


def test_the_limits_of_l1():
    good = episodes("runs/l1/seed0/best.pt", {"belt_gap": 20, "ore_gone": 18, "no_fault": 19})
    weak = episodes("runs/l1/seed1/best.pt", {"belt_gap": 20, "ore_gone": 17, "no_fault": 18})
    verdict = report.Result(SCRIPT + good + weak).verdict()
    assert [(name, met) for name, *_, met in verdict] == [("seed0", True)] * 3 + [("seed1", False)] * 3
    assert "ore_gone" in verdict[1][1]
    text = report.report(SCRIPT + good + weak, set())
    assert "18/20" in text and "NOT MET" in text and "2 seeds" in text


def test_only_the_same_situations_can_be_compared():
    with pytest.raises(ValueError, match="same situations"):
        report.Result(SCRIPT + episodes("a/b.pt", {"belt_gap": 20}))


def test_a_layout_is_recognised_whatever_the_amounts():
    for fault in NAMES:
        s = generate(1, fault)
        assert report.layout(s, False) == report.layout(generate(1, fault), False)
        assert report.layout(s, False) != report.layout(generate(2, fault), False)
    trained = {(seed, generate(seed, step=1).fault, 1) for seed in range(3000)}
    new = {(seed, generate(seed, step=1).fault, 1) for seed in range(5000, 5300)}
    same_place, anywhere = (report.seen_before(new, trained, moved) for moved in (False, True))
    assert same_place <= anywhere and len(same_place) < len(anywhere)
    assert report.seen_before(trained, trained, False) == trained


def test_success_without_what_was_trained_on(tmp_path):
    path = tmp_path / "train.jsonl.gz"
    observation = {"no": "matter"}
    step = {"did": None, "script": None, "disturbed": False}
    data.write(path, [Played(Job("noise", 0, 2), "belt_gap", trace=[step] * 2, observations=[observation] * 2)])
    assert report.cases_in(path) == {(0, "belt_gap", 2)}
    network = episodes("x/seed0/best.pt", {"belt_gap": 20, "ore_gone": 20, "no_fault": 20})
    assert report.Result(SCRIPT + network).without(report.cases_in(path)) == {"seed0": (59, 59)}


def test_two_faults_at_once_get_a_result_without_limits(tmp_path):
    pairs = {"coal_gone+belt_gap": 20, "chest_full+belt_gap": 10}
    script, network = episodes("script", dict.fromkeys(pairs, 20)), episodes("x/seed0/best.pt", pairs)
    result = report.Result(script + network)
    assert result.faults == [f for f in faults_in(4) if f in pairs] and not result.verdict()
    assert {name: len(e) for name, e in result.halves().items()} == {"with coal_gone": 40, "with belt_gap": 80, "with chest_full": 40}
    text = report.report(script + network, set())
    assert "30/40" in text and "seed0: 75.0%, the script 100.0%; no limit" in text and "NOT MET" not in text
    played = [Played(Job("script", 1, 4, "coal_gone+belt_gap"), "coal_gone+belt_gap", True, useless=0)]
    assert "coal_gone+belt_gap" in evaluate.table(played, ["script"])
    path = tmp_path / "train.jsonl.gz"
    step = {"did": None, "script": None, "disturbed": False}
    data.write(path, [Played(Job("noise", 0, 4), "coal_gone+belt_gap", trace=[step], observations=[{}])])
    assert report.cases_in(path) == {(0, "coal_gone+belt_gap", 4)}
