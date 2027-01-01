"""Chooses the best of a few models by letting them play.

On validation seeds, after a few random actions: on tidy situations they all
play almost without faults and nothing shows which one is better. "No fault" is
played untouched, because there any change is a failure. Never on test seeds.
"""

from __future__ import annotations

import json
import shutil
from collections import defaultdict
from pathlib import Path

from learn import seeds
from learn.collect import say
from learn.evaluate import evaluate
from learn.play import Lanes, Played

DISTURB = 5
FIRST = 50_000  # the seeds before it are for the validation data of learn.collect


def score(episodes: list[Played]) -> tuple[float, float]:
    """Success, and at equal success the reward."""
    return (sum(bool(e.success) for e in episodes) / len(episodes), sum(e.reward for e in episodes) / len(episodes))


def choose(playing: Lanes, candidates: list[Path], out: Path, faults: dict[int, list[str]], count: int) -> Path:
    """Copies the best to out/best.pt. `faults`: per step of L1 to play; `count`:
    seeds per fault."""
    episodes = defaultdict(list)
    for step, names in faults.items():
        for e in evaluate(playing, [str(c) for c in candidates], step, seeds.VALIDATION, count, names, DISTURB, FIRST):
            episodes[e.job.player].append(e)
    scores = {str(c): score(episodes[str(c)]) for c in candidates}
    for name, (success, reward) in scores.items():
        each = ", ".join(f"step {s} {score([e for e in episodes[name] if e.job.step == s])[0]:.3f}" for s in faults)
        say(f"  {name}: success {success:.3f} ({each}), reward {reward:.3f}")
    # At equal scores the first one: in DAgger that is the model it started from.
    winner = max(candidates, key=lambda c: scores[str(c)])
    say(f"best: {winner}")
    (out / "choice.json").write_text(json.dumps({"winner": str(winner), "scores": scores}, indent=1), encoding="utf-8")
    shutil.copyfile(winner, out / "best.pt")
    return out / "best.pt"
