"""The network plays in the real game, on seeds it never saw, next to a random
player and the script.

    python -m learn.evaluate --step 1 --seeds 100 --players random script runs/step1/seed0/best.pt

    python -m learn.evaluate --product steel-plate --players random near script <models> --out runs/l1/steel.jsonl

Every player gets the same situations. Episodes are written to --out as they
finish, one line each, with every action and what the script would have done. The
same command again only plays what is not in there yet.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from itertools import cycle
from pathlib import Path

from game.chains import SMELTED
from learn import seeds
from learn.collect import EVERY_FAULT, say
from learn.play import MAX_SERVERS, Job, Lanes, Played, is_model, lanes
from tasks.faults import L2, RIGHT_AS_IS, faults_in, generate

FAILURES = 5  # examples to show
KINDS = ("no furnace needed", "furnace needed")


class Record:
    """The episodes in a file, for these jobs. A model is known by its contents:
    another one at the same place is another player."""

    def __init__(self, path: Path, jobs: list[Job]):
        self.path, self.done = path, {}
        self.models = {p: hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16] if is_model(p) else None
                       for p in {j.player for j in jobs}}
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            return
        whole = path.read_bytes()
        whole = whole[:whole.rfind(b"\n") + 1]  # an interruption can cut the last line in two
        wanted = set(jobs)
        for line in whole.splitlines():
            r = json.loads(line)
            job = Job(r["player"], r["seed"], r["step"], r["fault"], product=r["product"], disturb=r.get("disturb", -1))
            if job not in wanted or r.get("model") != self.models[job.player]:
                raise SystemExit(f"{path} has episodes of something else, such as {job}; remove it or choose another --out")
            self.done[job] = Played(job, r["fault"], r["success"], r["reward"], r["actions"], r["useless"], r["trace"],
                                    product=r.get("asked"))
        if len(whole) < path.stat().st_size:
            path.write_bytes(whole)

    def add(self, e: Played) -> None:
        line = {"player": e.job.player, "fault": e.fault, "product": e.job.product, "asked": e.product, "seed": e.job.seed,
                "step": e.job.step, "disturb": e.job.disturb, "model": self.models[e.job.player], "success": e.success,
                "reward": e.reward, "actions": e.actions, "useless": e.useless, "trace": e.trace}
        with open(self.path, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(line) + "\n")


def evaluate(playing: Lanes, players: list[str], step: int, which: range, count: int,
             faults: list[str], disturb: int = 0, first: int = 0,
             product: str | None = None, out: Path | None = None) -> list[Played]:
    """`count` seeds per fault, and different ones for every fault. After random
    actions nothing can succeed where doing nothing is right, so there it is played as it is."""
    chosen = seeds.take(which, first, count * len(faults))
    jobs = [Job(p, seed, step, fault, product=product, disturb=0 if fault in RIGHT_AS_IS else disturb)
            for fault, seed in zip(cycle(faults), chosen) for p in players]
    record = Record(out, jobs) if out else None
    episodes = list(record.done.values()) if record else []
    todo = [j for j in jobs if j not in record.done] if record else jobs
    if episodes:
        say(f"{out}: {len(episodes)} of {len(jobs)} episodes were played before")
    for e in playing.play(todo, say) if todo else ():
        if record:
            record.add(e)
        episodes.append(e)
    return sorted(episodes, key=lambda e: (e.job.player, e.fault, e.job.seed))


def successes(episodes: list[Played]) -> dict[str, float]:
    """Per player, over all episodes."""
    won = defaultdict(list)
    for e in episodes:
        won[e.job.player].append(e.success)
    return {p: sum(w) / len(w) for p, w in won.items()}


def kind_of(e: Played) -> str:
    """Plates need a furnace: that is what a network that never built one forgets (F94)."""
    product = e.product or generate(e.job.seed, e.fault, e.job.step, e.job.product).product
    return KINDS[product in SMELTED]


def _short(player: str) -> str:
    """A model is called by its two directories, like seed0/dagger1."""
    return "/".join(Path(player).parent.parts[-2:]) if is_model(player) else player


def table(episodes: list[Played], players: list[str]) -> str:
    groups = defaultdict(list)
    for e in episodes:
        kind = [kind_of(e)] if e.job.step in L2.values() else []
        for fault in (e.fault, *kind, "all"):
            groups[fault, e.job.player].append(e)
    shown = [n for n in (*EVERY_FAULT, *KINDS, "all") if (n, players[0]) in groups]
    wide = max(16, 1 + max(map(len, shown)))
    lines = [f"{'fault':<{wide}}" + "".join(f"{_short(p):>15}" for p in players)]
    for fault in shown:
        lines.append(f"{fault:<{wide}}" + "".join(
            f"{sum(e.success for e in groups[fault, p]):>8}/{len(groups[fault, p]):<6}" for p in players))
    for name, value in (("actions", lambda e: e.actions), ("reward", lambda e: e.reward),
                        ("useless", lambda e: e.useless)):
        lines.append(f"{name:<{wide}}" + "".join(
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
    parser.add_argument("--step", type=int, choices=(1, 2, 3, 4, 5, *L2.values()), default=2,
                        help="1 to 5 of learning task L1; 6 to 9 are steps 1 to 4 of L2")
    parser.add_argument("--seeds", type=int, default=100, help="per fault")
    parser.add_argument("--on", choices=["validation", "test"], default="validation",
                        help="test only for a final result")
    parser.add_argument("--product", choices=seeds.EXAM,
                        help="the exam: a product nobody trained on, on all of its own seeds; use it once")
    parser.add_argument("--first", type=int, default=0, help="skip this many seeds, used by an earlier result")
    parser.add_argument("--without", nargs="*", choices=EVERY_FAULT, metavar="FAULT", default=[])
    parser.add_argument("--disturb", type=int, default=0,
                        help="random actions first, except where doing nothing is right")
    parser.add_argument("--servers", type=int, default=MAX_SERVERS)
    parser.add_argument("--out", type=Path, help="episodes; what is in there already is not played again")
    args = parser.parse_args()
    faults = [f for f in faults_in(args.step) if f not in args.without]
    which, count = seeds.test_of(args.step) if args.on == "test" else seeds.validation_of(args.step), args.seeds
    if args.product:
        if args.first or args.without or args.step != 2:
            parser.error("the exam is always the whole of step 2")
        which = seeds.EXAM[args.product]
        count = len(which) // len(faults)
    with lanes(args.servers) as playing:
        episodes = evaluate(playing, args.players, args.step, which, count, faults, args.disturb, args.first,
                            args.product, args.out)
    show(episodes, args.players)


if __name__ == "__main__":
    main()
