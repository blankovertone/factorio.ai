"""The script answers the saved situations again, into new files."""

import gzip
import json
import subprocess
import sys
from dataclasses import asdict

import pytest

from learn import data, relabel
from learn.play import Job, Played
from tasks.episode import MATERIAL_COST, Action
from tasks.teacher import script


@pytest.fixture
def rows(situations):
    """As learn.data writes them; the answers of every third one are wrong."""
    found = []
    for i, (o, t) in enumerate(situations):
        answer = asdict(Action("remove", 31, 31)) if i % 3 == 0 else t["script"]
        found.append({"seed": 2_000_000 + i, "fault": ("belt_gap", "ore_gone")[i % 2], "step": 2, "player": "a/model.pt",
                      "did": t["did"], "answer": answer, "observation": o})
    return found


def save(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)
    return path


@pytest.fixture
def source(tmp_path, rows):
    return save(tmp_path / "old" / "l1" / "train.jsonl.gz", rows)


@pytest.fixture
def target(tmp_path):
    return tmp_path / "new" / "l1" / "train.jsonl.gz"


@pytest.fixture(autouse=True)
def one_piece(monkeypatch):
    """Then it works in this process: faster, and a test can put another script there."""
    monkeypatch.setattr(relabel, "CHUNK", 10_000)


def without_answer(row):
    return {k: v for k, v in row.items() if k != "answer"}


def test_the_new_file_has_the_answers_of_the_script_and_nothing_else_changed(source, target, rows, situations, monkeypatch):
    monkeypatch.setattr(relabel, "CHUNK", 60)  # several pieces, so several processes
    before = source.read_bytes()
    result = relabel.relabel(source, target, processes=2)
    new = list(data.read(target))
    assert source.read_bytes() == before and [p.name for p in source.parent.iterdir()] == [source.name]
    assert list(map(without_answer, new)) == list(map(without_answer, rows))
    assert [Action(**r["answer"]) for r in new] == [script(o) for o, _ in situations]
    wrong = {f: sum(r["fault"] == f and r["answer"] == asdict(Action("remove", 31, 31)) for r in rows) for f in ("belt_gap", "ore_gone")}
    for fault, n in wrong.items():
        count = result["faults"][f"step 2 {fault}"]
        assert count["changed"] == n > 0 and count["situations"] == sum(r["fault"] == fault for r in rows)
    assert result["changed"] == sum(wrong.values()) == sum(result["kinds"].values()) and result["failed"] == 0
    assert result["seeds"] == [2_000_000, 2_000_000 + len(rows) - 1] and result["steps"] == {"2": len(rows)}
    assert not target.with_suffix(".parts").exists() and relabel.about(target) == result
    assert f"{sum(wrong.values())}" in relabel.table([result]).splitlines()[-2]


def test_training_sees_the_new_answers(source, target, rows):
    """What the old network did is compared with the new answer, not the old one."""
    relabel.relabel(source, target)
    samples, old = data.load([target]), data.load([source])
    assert len(samples) == len(rows) and samples.globals.equal(old.globals) and samples.value.equal(old.value)
    assert samples.differs.sum() < old.differs.sum()


def test_it_goes_on_where_it_stopped(source, target, rows, tmp_path, monkeypatch):
    monkeypatch.setattr(relabel, "CHUNK", 20)
    monkeypatch.setattr(relabel, "spread", lambda work, pieces, n: map(work, pieces))
    whole = relabel.relabel(source, tmp_path / "whole" / "l1" / "train.jsonl.gz")
    answered, answer = [], relabel._answer

    def stops(piece):
        if len(answered) == 3:
            raise KeyboardInterrupt
        answered.append(piece[0])
        answer(piece)
    monkeypatch.setattr(relabel, "_answer", stops)
    with pytest.raises(KeyboardInterrupt):
        relabel.relabel(source, target)
    assert not target.exists() and relabel.about(target) is None
    # The power went off between the answers and the counts of a piece: that one again.
    (target.with_suffix(".parts") / "000001.json").unlink()
    again = []
    monkeypatch.setattr(relabel, "_answer", lambda piece: again.append(piece[0][-6:]) or answer(piece))
    assert relabel.relabel(source, target) == whole
    assert again == ["000001", *(f"{n:06}" for n in range(3, -(-len(rows) // 20)))]
    assert list(data.read(target)) == list(data.read(tmp_path / "whole" / "l1" / "train.jsonl.gz"))
    again.clear()
    assert relabel.relabel(source, target) == whole and not again


def test_two_scripts_are_never_mixed(source, target, monkeypatch):
    relabel.relabel(source, target)
    before = target.read_bytes()
    monkeypatch.setattr(relabel, "SCRIPT", "another one")
    with pytest.raises(SystemExit, match="another script"):
        relabel.relabel(source, target)
    relabel.about_file(target).unlink()
    with pytest.raises(SystemExit, match="not made by learn.relabel"):
        relabel.relabel(source, target)
    assert target.read_bytes() == before
    target.unlink()
    parts = target.with_suffix(".parts")
    parts.mkdir()
    (parts / "of").write_text("{}")
    with pytest.raises(SystemExit, match="another script or source"):
        relabel.relabel(source, target)


def test_no_answer_and_an_error_are_counted(source, target, rows, monkeypatch):
    def sometimes(observation):
        if observation == rows[4]["observation"]:
            raise KeyError("strange")
        return Action("done")
    monkeypatch.setattr(relabel, "script", sometimes)
    monkeypatch.setattr(relabel, "plan", lambda o: None if o == rows[5]["observation"] else [])
    failing = [r for r in rows if r["observation"] == rows[4]["observation"]]
    hopeless = [r for r in rows if r["observation"] == rows[5]["observation"]]
    result = relabel.relabel(source, target)
    assert (result["failed"], result["gave_up"]) == (len(failing), len(hopeless))
    new = list(data.read(target))
    assert len(new) == len(rows) - len(failing)  # without an answer there is nothing to learn
    assert sum(r["observation"] == rows[5]["observation"] for r in new) == len(hopeless)  # "done" is an answer
    kept_apart = list(data.read(target.with_name("train.failed.gz")))
    assert [without_answer(r) for r in failing] == [{k: v for k, v in without_answer(r).items() if k != "error"} for r in kept_apart]
    assert all("strange" in r["error"] for r in kept_apart)
    text = "\n".join(relabel.warnings([result]))
    assert f"in {len(hopeless)} situations" in text and f"on {len(failing)} situations" in text


def test_a_script_that_always_fails_stops_it(source, target, monkeypatch):
    monkeypatch.setattr(relabel, "script", lambda o: o["something new"])
    with pytest.raises(RuntimeError, match="fails on every situation.*something new"):
        relabel.relabel(source, target)
    assert not target.exists()


def test_a_script_that_changes_what_it_sees_is_noticed(source, target, monkeypatch):
    def careless(observation):
        observation["actions_left"] -= 1
        return Action("fill", 1, 1)
    monkeypatch.setattr(relabel, "script", careless)
    with pytest.raises(RuntimeError, match="more than the answer changed"):
        relabel.relabel(source, target)
    assert not target.exists()


def test_other_prices_are_reported(source, target, monkeypatch):
    result = relabel.relabel(source, target)
    assert not any("costs" in text for text in relabel.warnings([result]))  # as the game says, not only as we think
    monkeypatch.setattr(relabel, "MATERIAL_COST", 2 * MATERIAL_COST)
    assert any("a belt costs 0.0015, and now it is 0.003" in text for text in relabel.warnings([result]))


def test_which_files_and_every_file_once(tmp_path):
    a, b = tmp_path / "l1", tmp_path / "l1-more"
    for name in ("l1/train", "l1/validation", "l1/seed0/dagger1/train", "l1/seed1/dagger1/train", "l1/other",
                 "l1-more/seed0/round1/real", "l1-more/seed0/round1/grass"):
        save(tmp_path / f"{name}.jsonl.gz", [])
    to = tmp_path / "to"

    def names(seeds):
        return [t.relative_to(to).as_posix().removesuffix(".jsonl.gz") for t in relabel.targets([a, b], seeds, to).values()]
    shared = ["l1/train", "l1/validation"]
    assert names([]) == shared
    assert names([1]) == [*shared, "l1/seed1/dagger1/train"]
    assert names([0, 1]) == [*shared, "l1/seed0/dagger1/train", "l1/seed1/dagger1/train",
                             "l1-more/seed0/round1/grass", "l1-more/seed0/round1/real"]
    with pytest.raises(SystemExit, match="same name"):
        relabel.targets([a, tmp_path / "x" / "l1"], [0], to)
    with pytest.raises(SystemExit, match="does not exist"):
        relabel.targets([tmp_path / "nothing"], [0], to)


def test_the_time_of_what_is_left(source, target, rows, tmp_path):
    other = save(source.with_name("validation.jsonl.gz"), rows[:30])
    files = {source: target, other: target.with_name("validation.jsonl.gz")}
    assert relabel.seconds(files) > 0 and relabel.situations_in(source) == len(rows)
    data.load([source])
    assert relabel.situations_in(source) == len(rows)  # now from the file beside it
    for s, t in files.items():
        relabel.relabel(s, t)
    assert relabel.seconds(files) == 0 and relabel.situations_in(other, files[other]) == 30


def test_its_processes_do_not_load_torch():
    """16 of them would take gigabytes."""
    code = "import sys, learn.relabel; sys.exit('torch' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], cwd=relabel.RUNS.parent).returncode == 0


def test_what_learn_data_writes_can_be_answered_again(situations, tmp_path):
    path = tmp_path / "old" / "train.jsonl.gz"
    data.write(path, [Played(Job("noise", 7, 2), "belt_gap", trace=[t for _, t in situations], observations=[o for o, _ in situations])])
    result = relabel.relabel(path, tmp_path / "new" / "train.jsonl.gz")
    assert result["situations"] == len(situations) and result["changed"] == 0
    assert list(data.read(tmp_path / "new" / "train.jsonl.gz")) == list(data.read(path))
