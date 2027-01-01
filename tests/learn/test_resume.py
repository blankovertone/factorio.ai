"""An interruption after hours must not cost what was played. No game needed."""

import gzip
import json
from contextlib import contextmanager

import pytest

from learn import collect, dagger, data, maps, seeds
from learn.evaluate import evaluate
from learn.play import Job, Played


class Stopped(Exception):
    pass


class Lanes:
    """Stops after some episodes, like a server that has an error."""

    def __init__(self, stop_after: int | None = None):
        self.stop_after, self.played = stop_after, []

    def play(self, jobs, log=None):
        for job in jobs:
            if len(self.played) == self.stop_after:
                raise Stopped
            self.played.append(job)
            action = {"kind": "done"}
            trace = [{"disturbed": False, "did": action, "script": action, "same": True, "failed": None}] * 2
            yield Played(job, job.fault or "belt_gap", True, job.seed % 7 / 7, 1, 0, trace,
                         [{"seed": job.seed, "n": n} for n in range(2)] if job.keep else [])


@pytest.fixture
def model(tmp_path):
    path = tmp_path / "seed0" / "best.pt"
    path.parent.mkdir()
    path.write_bytes(b"weights")
    return path


def play(playing, model, out, disturb=5):
    return evaluate(playing, ["script", str(model)], 4, seeds.TEST_PAIRS, 10, ["coal_gone+belt_gap", "belt_gap"], disturb, out=out)


def test_evaluate_goes_on_where_it_stopped(tmp_path, model):
    out, whole, first, second = tmp_path / "a" / "test.jsonl", Lanes(), Lanes(13), Lanes()
    with pytest.raises(Stopped):
        play(first, model, out)
    assert len(out.read_bytes().splitlines()) == 13
    out.write_bytes(out.read_bytes()[:-30])  # the power went off in the middle of a line
    episodes = play(second, model, out)
    assert episodes == play(whole, model, tmp_path / "b.jsonl") and len(episodes) == 40
    assert len(second.played) == 40 - 12 and not set(second.played) & set(first.played[:12])
    lines = [sorted(map(json.dumps, map(json.loads, path.open()))) for path in (out, tmp_path / "b.jsonl")]
    assert lines[0] == lines[1]
    nothing = Lanes(0)
    assert play(nothing, model, out) == episodes


def test_evaluate_refuses_episodes_of_something_else(tmp_path, model):
    out = tmp_path / "test.jsonl"
    play(Lanes(), model, out)
    with pytest.raises(SystemExit, match="something else"):
        play(Lanes(), model, out, disturb=0)
    model.write_bytes(b"trained again")
    before = out.read_bytes()
    with pytest.raises(SystemExit, match="something else"):
        play(Lanes(), model, out)
    assert out.read_bytes() == before


def _content(path):
    return sorted(json.dumps(r) for r in data.read(path))


def _all_ways(monkeypatch, tmp_path, model):
    """Collecting, DAgger and the validation data for real maps: what each plays,
    and the file it makes."""
    playing = []

    @contextmanager
    def lanes(n):
        yield playing[0]

    monkeypatch.setattr(collect, "lanes", lanes)
    monkeypatch.setattr(maps, "lanes", lanes)
    plan = maps.Plan(name="m", validation=85)  # of each of two steps
    return playing, {
        "collect": (lambda: collect.collect("c", 2, {"train": 170}, 1, []), "c/train.jsonl.gz"),
        "dagger": (lambda: dagger.corrected(playing[0], model, data.RUNS / "d.jsonl.gz", 3, 0, 170, []), "d.jsonl.gz"),
        "maps": (lambda: maps.collect_validation(plan), "m/validation.jsonl.gz")}


@pytest.mark.parametrize("way", ["collect", "dagger", "maps"])
def test_collecting_goes_on_where_it_stopped(way, tmp_path, model, monkeypatch):
    playing, ways = _all_ways(monkeypatch, tmp_path, model)
    work, name = ways[way]
    monkeypatch.setattr(data, "RUNS", tmp_path / "whole")
    playing[:] = [Lanes()]
    work()
    wanted = _content(data.RUNS / name)
    monkeypatch.setattr(data, "RUNS", tmp_path / "stopped")
    playing[:] = [first := Lanes(130)]
    with pytest.raises(Stopped):
        work()
    assert not (data.RUNS / name).exists()
    playing[:] = [second := Lanes()]
    work()
    assert _content(data.RUNS / name) == wanted and len(wanted) == 340
    assert len(second.played) == 170 - 2 * data.PIECE and len(first.played) == 130
    assert [p.name for p in (data.RUNS / name).parent.iterdir() if p.is_file()] == [name.split("/")[-1]]
    if way != "dagger":  # learn.dagger and learn.maps look for the file before they call it
        playing[:] = [Lanes(0)]
        work()


def test_pieces_of_another_run_are_refused(tmp_path):
    path, job = tmp_path / "train.jsonl.gz", Job("noise", 1, 2, keep=True)
    with pytest.raises(Stopped):
        data.write(path, Lanes(data.PIECE).play([job] * 99))
    with pytest.raises(ValueError, match="another run"):
        data.left(path, [Job("noise", 2, 2)])
    assert data.left(path, [job, Job("noise", 2, 2)]) == [Job("noise", 2, 2)]


def test_one_file_of_many_pieces_reads_as_one(tmp_path):
    path = tmp_path / "train.jsonl.gz"
    assert data.write(path, Lanes().play([Job("noise", s, 2, keep=True) for s in range(120)])) == 240
    with gzip.open(path, "rt", encoding="utf-8") as f:
        assert [json.loads(line)["seed"] for line in f] == [s for s in range(120) for _ in range(2)]
