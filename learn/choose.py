"""Chooses the best of a few models by letting them play.

On validation seeds, after a few random actions: on tidy situations they all
play almost without faults and nothing shows which one is better. "No fault" is
played untouched, because there any change is a failure. Never on test seeds.

A better average can hide one fault that got much worse (F83). With a `floor`, a
model that loses more than ALLOWED_DROP of the seeds of any fault against the
floor cannot win. After a change of the script the floor still plays the old way:
then it is only there to compare with.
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
ALLOWED_DROP = 0.05  # 3 of 60 seeds: less than that is mostly luck
FIRST = 50_000  # the seeds before it are for the validation data of learn.collect


def score(episodes: list[Played]) -> tuple[float, float]:
    """Success, and at equal success the reward."""
    return (sum(bool(e.success) for e in episodes) / len(episodes), sum(e.reward for e in episodes) / len(episodes))


def won(episodes: list[Played]) -> dict[str, int]:
    """Episodes that succeeded, per step and fault."""
    found = dict.fromkeys((f"step {e.job.step} {e.fault}" for e in episodes), 0)
    for e in episodes:
        found[f"step {e.job.step} {e.fault}"] += bool(e.success)
    return found


def choose(playing: Lanes, candidates: list[Path], out: Path, faults: dict[int, list[str]], count: int,
           floor: Path | None = None, floor_can_win: bool = True) -> Path:
    """Copies the best to out/best.pt. After an interruption it plays only what is missing. `faults`: per step of L1 to play; `count`:
    seeds per fault; `floor`: one of the candidates, see above."""
    episodes = defaultdict(list)
    for step, names in faults.items():
        for e in evaluate(playing, [str(c) for c in candidates], step, seeds.VALIDATION, count, names, DISTURB, FIRST,
                          out=out / f"choice_step{step}.jsonl"):
            episodes[e.job.player].append(e)
    scores = {str(c): score(episodes[str(c)]) for c in candidates}
    for name, (success, reward) in scores.items():
        each = ", ".join(f"step {s} {score([e for e in episodes[name] if e.job.step == s])[0]:.3f}" for s in faults)
        say(f"  {name}: success {success:.3f} ({each}), reward {reward:.3f}")
    each_fault = {name: won(episodes[name]) for name in scores}
    allowed = list(candidates)
    if floor:
        least = {k: n - ALLOWED_DROP * count for k, n in each_fault[str(floor)].items()}
        for c in candidates:
            if worse := [f"{k} {n}" for k, n in each_fault[str(c)].items() if n < least[k]]:
                say(f"  {c} cannot win, too far below {floor}: {', '.join(worse)} of {count}")
                allowed.remove(c)
    if floor and not floor_can_win:
        allowed.remove(floor)
    if below_floor := not allowed:
        say(f"  WARNING: every model is too far below {floor} at some fault; the best of them is taken")
        allowed = [c for c in candidates if c != floor]
    # At equal scores the first one: in DAgger that is the model it started from.
    winner = max(allowed, key=lambda c: scores[str(c)])
    say(f"best: {winner}")
    (out / "choice.json").write_text(json.dumps({"winner": str(winner), "scores": scores, "won": each_fault, "of": count,
                                                 "below_floor": below_floor}, indent=1), encoding="utf-8")
    shutil.copyfile(winner, out / "best.pt")
    return out / "best.pt"
