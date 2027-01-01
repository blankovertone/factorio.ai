"""The result of learning task 1, from the episodes of learn.evaluate.

    python -m learn.report runs/l1/test.jsonl --trained-on runs/l1/train.jsonl.gz runs/l1/seed*/dagger*/train.jsonl.gz

Per fault: success, reward and useless buildings, for random, the script and
every network; whether that meets the limits of L1; and the success on layouts
that were not in the training data. Two faults at once have no limit yet.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
from collections import defaultdict
from collections.abc import Iterable
from functools import cache
from glob import glob
from pathlib import Path

from learn.collect import EVERY_FAULT
from learn.play import is_model
from tasks.faults import NAMES, Situation, generate

# L1, "Wanneer is het gelukt?": of what the script reaches, per fault, untouched.
OF_SCRIPT, PER_FAULT, UNTOUCHED = 0.95, 0.90, 0.95
Case = tuple[int, str, int]  # seed, fault, step


def layout(s: Situation, moved: bool) -> tuple:
    """What makes two situations the same exercise. Left out: amounts, iron or
    copper, how long it ran before, scenery that is in nobody's way, and the rest of
    a real map. With `moved` also where on the field it is."""
    chain = [(p.name, p.x, p.y, p.direction, p.coal > 0) for p in s.chain]
    build = [(p.name, p.x, p.y, p.direction, p.coal > 0) for p in s.changes.build]
    remove = [("", *t) for t in s.changes.remove]
    obstacles = [(o.kind, o.x, o.y, o.direction) for o in (*s.changes.obstacles, *s.changes.crowd)]
    ore = [("", o.x, o.y, o.w, o.h) for o in s.changes.ore or ()]
    dx, dy = (min(p.x for p in s.chain), min(p.y for p in s.chain)) if moved else (0, 0)
    return (s.fault, s.cut is not None, s.product.endswith("-plate"), s.product == "coal", s.changes.fill_chest, *(
        tuple((name, x - dx, y - dy, *more) for name, x, y, *more in part)
        for part in (chain, build, remove, obstacles, ore)))


def cases_in(path: Path) -> set[Case]:
    """The situations in a file of learn.data, read from the start of each line:
    the rest is long and not needed."""
    start = re.compile(r'\{"seed": (\d+), "fault": "([\w+]+)", "step": (\d+),')
    with gzip.open(path, "rt", encoding="utf-8") as f:
        found = [start.match(line) for line in f]
    if None in found:
        raise ValueError(f"{path} is not a file with situations")
    return {(int(m[1]), m[2], int(m[3])) for m in found}


@cache
def _layout(case: Case, moved: bool) -> tuple:
    return layout(generate(*case), moved)


def seen_before(cases: Iterable[Case], trained_on: set[Case], moved: bool) -> set[Case]:
    known = {_layout(c, moved) for c in trained_on}
    return {c for c in cases if _layout(c, moved) in known}


def _case(e: dict) -> Case:
    return e["seed"], e["fault"], e["step"]


def rate(episodes: list[dict]) -> float:
    return sum(e["success"] for e in episodes) / len(episodes) if episodes else float("nan")


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else float("nan")


def _name(player: str) -> str:
    return Path(player).parent.name if is_model(player) else player


class Result:
    def __init__(self, episodes: list[dict]):
        self.episodes = episodes
        self.of: dict[tuple[str, str], list[dict]] = defaultdict(list)
        for e in episodes:
            for fault in (e["fault"], "all"):
                self.of[e["player"], fault].append(e)
        self.players = sorted({e["player"] for e in episodes}, key=lambda p: (is_model(p), p))
        self.networks = [p for p in self.players if is_model(p)]
        self.faults = [f for f in EVERY_FAULT if any(e["fault"] == f for e in episodes)]
        played = {p: sorted(map(_case, self.of[p, "all"])) for p in self.players}
        if len({tuple(c) for c in played.values()}) != 1:
            raise ValueError("not every player played the same situations")

    def table(self, total: bool = True) -> str:
        return self.rows({f: [e for p in self.players for e in self.of[p, f]]
                          for f in (*self.faults, *(["all"] if total else []))})

    def rows(self, groups: dict[str, list[dict]]) -> str:
        """One row per group of episodes, one column per player.
        useless: buildings left without a use, on average per success. After a
        failure everything was useless, so there it says nothing."""
        width = max(16, *map(len, groups))
        lines = [f"{'':<{width}}" + "".join(f" | {_name(p):^24}" for p in self.players),
                 f"{'':<{width}}" + f" | {'success':>9}{'reward':>7}{'useless':>8}" * len(self.players)]
        for group, episodes in groups.items():
            cells = []
            for p in self.players:
                played = [e for e in episodes if e["player"] == p]
                useless = _mean([e["useless"] for e in played if e["success"]])
                cells.append(f" | {f'{sum(e['success'] for e in played)}/{len(played)}':>9}"
                             f"{_mean([e['reward'] for e in played]):>7.3f}{useless:>8.2f}")
            lines.append(f"{group:<{width}}" + "".join(cells))
        return "\n".join(lines).replace("nan", "  -")

    def halves(self) -> dict[str, list[dict]]:
        """Per fault all pairs it is in: of one pair there are only a few episodes."""
        found = {f: [e for e in self.episodes if "+" in e["fault"] and f in e["fault"].split("+")] for f in NAMES}
        return {f"with {f}": played for f, played in found.items() if played}

    def verdict(self) -> list[tuple[str, str, float, float, bool]]:
        """network, what, value, limit, met"""
        rows = []
        if any("+" in f for f in self.faults):
            return rows
        for p in self.networks:
            weakest = min((f for f in self.faults if f != "no_fault"), key=lambda f: rate(self.of[p, f]))
            checks = [("of what the script reaches", rate(self.of[p, "all"]) / rate(self.of["script", "all"]), OF_SCRIPT),
                      (f"weakest fault, {weakest}", rate(self.of[p, weakest]), PER_FAULT)]
            if "no_fault" in self.faults:
                checks.append(("no fault left alone", rate(self.of[p, "no_fault"]), UNTOUCHED))
            rows += [(_name(p), what, value, limit, value >= limit) for what, value, limit in checks]
        return rows

    def without(self, seen: set[Case]) -> dict[str, tuple[int, int]]:
        """Per network: successes and episodes on what is left."""
        left = {p: [e for e in self.of[p, "all"] if _case(e) not in seen] for p in self.networks}
        return {_name(p): (sum(e["success"] for e in played), len(played)) for p, played in left.items()}


def report(episodes: list[dict], trained_on: set[Case]) -> str:
    if any(e.get("product") for e in episodes):
        raise ValueError("these episodes are from the exam; see learn.exam")
    result = Result(episodes)
    lines = [result.table(), ""]
    if halves := result.halves():
        lines += [result.rows(halves), ""]
        lines += [f"{_name(p)}: {rate(result.of[p, 'all']):.1%}, the script {rate(result.of['script', 'all']):.1%}; no limit"
                  for p in result.networks]
    for name, what, value, limit, met in result.verdict():
        lines.append(f"{name}: {what} {value:.1%}, limit {limit:.0%}: {'met' if met else 'NOT MET'}")
    if len(result.networks) > 1:
        rates = [rate(result.of[p, "all"]) for p in result.networks]
        lines.append(f"{len(rates)} seeds: {min(rates):.1%} to {max(rates):.1%}, on average {_mean(rates):.1%}")
    cases = set(map(_case, episodes))
    if trained_on:
        for moved, what in ((False, "on the same place"), (True, "anywhere on the field")):
            seen = seen_before(cases, trained_on, moved)
            lines += ["", f"{len(seen)} of {len(cases)} layouts were also trained on, {what}. Success on the others:"]
            lines += [f"  {name}: {won}/{n}" + (f" ({won / n:.1%})" if n else "")
                      for name, (won, n) in result.without(seen).items()]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("episodes", type=Path)
    parser.add_argument("--trained-on", nargs="*", default=[], help="data files; * is allowed")
    args = parser.parse_args()
    # PowerShell does not fill in the * itself.
    files = [Path(f) for pattern in args.trained_on for f in glob(pattern)]
    if args.trained_on and not files:
        raise SystemExit("no training data found")
    with open(args.episodes, encoding="utf-8") as f:
        episodes = [json.loads(line) for line in f]
    print(report(episodes, set().union(*map(cases_in, files))))


if __name__ == "__main__":
    main()
