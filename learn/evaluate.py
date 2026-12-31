"""The network plays in the real game, on seeds it never saw, next to a random
player and the script.

    python -m learn.evaluate --step 1 --seeds 100 --players random script runs/step1/seed0/best.pt

    python -m learn.evaluate --product steel-plate --players random near script <models> --out runs/l1/steel.jsonl

Every player gets the same situations. Episodes are written to --out, one line
each, with every action and what the script would have done.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from collections.abc import Iterable
from itertools import cycle
from pathlib import Path

from learn import seeds
from learn.collect import say
from learn.play import MAX_SERVERS, Job, Lanes, Played, is_model, lanes
from tasks.faults import NAMES, WITH_OBSTACLE

FAILURES = 5  # examples to show


def faults_of(step: int, without: Iterable[str] = ()) -> list[str]:
    return [f for f in NAMES if f not in without and (step > 1 or f not in WITH_OBSTACLE)]


def evaluate(playing: Lanes, players: list[str], step: int, which: range, count: int,
             faults: list[str], disturb: int = 0, first: int = 0,
             product: str | None = None) -> list[Played]:
    """`count` seeds per fault, and different ones for every fault. After random
    actions "no fault" cannot succeed any more, so there it is played as it is."""
    chosen = seeds.take(which, first, count * len(faults))
    jobs = [Job(p, seed, step, fault, product=product, disturb=0 if fault == "no_fault" else disturb)
            for fault, seed in zip(cycle(faults), chosen) for p in players]
    return sorted(playing.play(jobs, say), key=lambda e: (e.job.player, e.fault, e.job.seed))


def successes(episodes: list[Played]) -> dict[str, float]:
    """Per player, over all episodes."""
    won = defaultdict(list)
    for e in episodes:
        won[e.job.player].append(e.success)
    return {p: sum(w) / len(w) for p, w in won.items()}


def _short(player: str) -> str:
    """A model is called by its two directories, like seed0/dagger1."""
    return "/".join(Path(player).parent.parts[-2:]) if is_model(player) else player


def table(episodes: list[Played], players: list[str]) -> str:
    groups = defaultdict(list)
    for e in episodes:
        for fault in (e.fault, "all"):
            groups[fault, e.job.player].append(e)
    lines = [f"{'fault':<16}" + "".join(f"{_short(p):>15}" for p in players)]
    for fault in [n for n in (*NAMES, "all") if (n, players[0]) in groups]:
        lines.append(f"{fault:<16}" + "".join(
            f"{sum(e.success for e in groups[fault, p]):>8}/{len(groups[fault, p]):<6}" for p in players))
    for name, value in (("actions", lambda e: e.actions), ("reward", lambda e: e.reward),
                        ("useless", lambda e: e.useless)):
        lines.append(f"{name:<16}" + "".join(
            f"{sum(map(value, groups['all', p])) / len(groups['all', p]):>12.3f}   " for p in players))
    return "\n".join(lines)


def agreement(episodes: list[Played]) -> str:
    """A different answer is only a mistake when the episode is lost by it."""
    decisions = [(t["same"], e.success) for e in episodes for t in e.trace if not t["disturbed"]]
    counts = Counter(decisions)
    return (f"{len(decisions)} decisions, {counts[True, True] + counts[True, False]} as the script; "
            f"of the others {counts[False, True]} in episodes that succeeded, {counts[False, False]} in lost ones")


def first_difference(e: Played) -> str:
    n, t = next(((n, t) for n, t in enumerate(e.trace)
                 if not t["same"] and not t["disturbed"]), (None, None))
    if t is None:
        return f"{e.fault}, seed {e.job.seed}: did what the script says and still failed"
    did, wanted = ({k: v for k, v in a.items() if v is not None} for a in (t["did"], t["script"]))
    return f"{e.fault}, seed {e.job.seed}, {e.actions} actions; decision {n + 1}: did {did}, script {wanted}"


def write(path: Path, episodes: list[Played]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for e in episodes:
            f.write(json.dumps({"player": e.job.player, "fault": e.fault, "product": e.job.product, "seed": e.job.seed, "step": e.job.step,
                                "success": e.success, "reward": e.reward, "actions": e.actions,
                                "useless": e.useless, "trace": e.trace}) + "\n")


def show(episodes: list[Played], players: list[str]) -> None:
    print(table(episodes, players))
    for p in [p for p in players if is_model(p)]:
        mine = [e for e in episodes if e.job.player == p]
        print(f"{p}: {agreement(mine)}")
        for e in [e for e in mine if not e.success][:FAILURES]:
            print(f"  lost: {first_difference(e)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--players", nargs="+", required=True, help="random, near, idle, script or a model file")
    parser.add_argument("--step", type=int, default=2, help="of learning task L1")
    parser.add_argument("--seeds", type=int, default=100, help="per fault")
    parser.add_argument("--on", choices=["validation", "test"], default="validation",
                        help="test only for a final result")
    parser.add_argument("--product", choices=seeds.EXAM,
                        help="the exam: a product nobody trained on, on all of its own seeds; use it once")
    parser.add_argument("--first", type=int, default=0, help="skip this many seeds, used by an earlier result")
    parser.add_argument("--without", nargs="*", choices=NAMES, default=[])
    parser.add_argument("--disturb", type=int, default=0,
                        help="random actions first, except for no_fault")
    parser.add_argument("--servers", type=int, default=MAX_SERVERS)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    faults = faults_of(args.step, args.without)
    which, count = seeds.TEST if args.on == "test" else seeds.VALIDATION, args.seeds
    if args.product:
        if args.first or args.without or args.step != 2:
            parser.error("the exam is always the whole of step 2")
        which = seeds.EXAM[args.product]
        count = len(which) // len(faults)
    with lanes(args.servers) as playing:
        episodes = evaluate(playing, args.players, args.step, which, count, faults, args.disturb, args.first,
                            args.product)
    show(episodes, args.players)
    if args.out:
        write(args.out, episodes)


if __name__ == "__main__":
    main()
