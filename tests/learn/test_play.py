"""Whole episodes: the players of tasks/ and a network, side by side."""

import subprocess
import sys
import threading
from pathlib import Path

import pytest
import torch

from game.server import ServerError
from learn import play as playing
from learn.evaluate import evaluate, faults_of, successes, table
from learn.network import Network, Shape, save
from learn.play import NOISE, Job, Played, Players, play
from learn.recipes import RepairWithRecipes
from tasks.episode import MAX_ACTIONS


class OneLane:
    """Like Lanes, on the server of the tests."""

    def __init__(self, w):
        self.env, self.players = RepairWithRecipes(w), Players()

    def play(self, jobs, log):
        return [play(self.env, self.players.get(j), j) for j in jobs]


def test_script_beside_an_untrained_network(w, tmp_path):
    torch.manual_seed(0)  # without it a lucky one fills the machine that needs coal
    save(Network(Shape(width=8)), tmp_path / "new.pt")
    players = ["script", str(tmp_path / "new.pt")]
    episodes = evaluate(OneLane(w), players, 1, range(600, 700), 1, ["belt_gap", "ore_gone"])
    assert successes(episodes) == {"script": 1, players[1]: 0}
    assert {(e.job.player, e.fault) for e in episodes} == {(p, f) for p in players for f in ("belt_gap", "ore_gone")}
    assert "belt_gap" in table(episodes, players) and tmp_path.name in table(episodes, players)


def test_collecting_disturbs_some_episodes_and_ends_before_the_test(w):
    lane = OneLane(w)
    episodes = lane.play([Job(NOISE, seed, 1, test=False, keep=True) for seed in range(700, 720)], print)
    disturbed = [e for e in episodes if any(t["did"] != t["script"] for t in e.trace)]
    assert 5 <= len(disturbed) < 20
    for e in episodes:
        assert e.success is None and len(e.observations) == len(e.trace) <= MAX_ACTIONS
        assert e.trace[-1]["script"]["kind"] == "done" or len(e.trace) == MAX_ACTIONS or e in disturbed


def test_a_disturbance_is_the_same_for_every_player(w):
    first, second = OneLane(w).play([Job(p, 705, 1, "belt_gap", disturb=3) for p in ("script", "idle")], print)
    assert [t["did"] for t in first.trace[:3]] == [t["did"] for t in second.trace[:3]]
    assert [t["disturbed"] for t in first.trace[:4]] == [True] * 3 + [False]
    assert first.success and not second.success


def test_a_lane_connects_again_after_a_hiccup(monkeypatch):
    class Server:
        def __init__(self, failures):
            self.failures = failures

        def connect(self):
            self.failures -= 1
            if self.failures >= 0:
                raise ServerError("catastrophic failure")
            return "rcon"

    monkeypatch.setattr(playing, "World", lambda rcon: rcon)
    monkeypatch.setattr(playing.time, "sleep", lambda _: None)
    assert playing._connect(Server(2), threading.Lock()) == "rcon"
    with pytest.raises(ServerError):
        playing._connect(Server(3), threading.Lock())


def test_the_program_ends_after_an_error():
    """It once waited forever for somebody to take the jobs that were left."""
    code = """if True:
        from game.server import Server
        from learn.play import Job, Lanes
        lanes = Lanes([Server("net-nowhere", 1, 1)])
        try:
            list(lanes.play([Job("idle", s, 1) for s in range(20_000)]))
        finally:
            lanes.close()"""
    r = subprocess.run([sys.executable, "-c", code], cwd=Path(playing.__file__).parent.parent, timeout=90,
                       capture_output=True, text=True)
    assert r.returncode and "net-nowhere is not running" in r.stderr


def test_step_1_has_no_obstacles():
    assert "water_between" in faults_of(2) and "water_between" not in faults_of(1)
    assert "chest_full" not in faults_of(1, ["chest_full"])


def test_the_same_job_gives_the_same_episode(w):
    lane, job = OneLane(w), Job(NOISE, 703, 2, test=False, keep=True)
    first, _, again = lane.play([job, Job("near", 1, 2), job], print)
    assert isinstance(first, Played) and first == again
