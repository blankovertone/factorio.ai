"""From the recorded games of the script to a finished network, for every seed.

    python -m learn.dagger --name l1 --step 2 --seeds 0 1 2

First it learns from the script. Then, in every round, the network plays, the
script says for each situation what it would have done, and the network learns
from that as well (DAgger): imitation alone never shows the situations that follow
from its own mistakes. In half of the episodes it starts after a few random
actions, or a good network would show almost nothing new.

What is finished is skipped, so the same command goes on after an interruption.
The result is runs/<name>/seed<n>/best.pt.
"""

from __future__ import annotations

import argparse
import shutil
from dataclasses import dataclass
from pathlib import Path

from learn import data, seeds
from learn.choose import DISTURB, choose
from learn.collect import EVERY_FAULT, is_wanted, paths, say
from learn.pace import GPU_SHARE
from learn.play import MAX_SERVERS, Job, Lanes, lanes
from learn.train import train
from tasks.faults import faults_in


@dataclass(frozen=True)
class Plan:
    name: str
    step: int
    rounds: int
    episodes: int  # per round
    first_steps: int
    round_steps: int
    round_rate: float
    check: int  # validation seeds per fault to choose a model with
    without: list[str]
    servers: int
    gpu_share: float


def corrected(playing: Lanes, model: Path, target: Path, step: int, first: int, episodes: int,
              without: list[str], chosen: list[int] | None = None) -> None:
    """The network plays; every situation gets the answer of the script. `chosen`:
    these seeds, instead of `episodes` seeds from `first`."""
    jobs = [Job(str(model), seed, step, test=False, keep=True, disturb=seed % 2 * DISTURB)
            for seed in chosen or seeds.take(seeds.DAGGER, first, episodes) if is_wanted(seed, step, without)]
    jobs = data.left(target, jobs)
    differ = decisions = 0

    def counted():
        nonlocal differ, decisions
        for e in playing.play(jobs, say):
            mine = [t["same"] for t in e.trace if not t["disturbed"]]
            differ += mine.count(False)
            decisions += len(mine)
            yield e
    data.write(target, counted())
    say(f"{decisions} decisions of the network in the {len(jobs)} episodes played now; the script disagrees with {differ}")


def learn_from(plan: Plan, seed: int, files: list[Path], out: Path, start: Path | None) -> Path:
    if (out / "best.pt").exists():
        say(f"{out}: done before")
        return out / "best.pt"
    steps, rate = (plan.round_steps, plan.round_rate) if start else (plan.first_steps, 1e-3)
    candidates = train(data.load(files), data.load([paths(plan.name)["validation"]]), out, seed, steps, rate, start,
                       gpu_share=plan.gpu_share)
    with lanes(plan.servers) as playing:
        return choose(playing, [*([start] if start else []), *candidates], out,
                      {plan.step: [f for f in faults_in(plan.step) if f not in plan.without]}, plan.check)


def run(plan: Plan, seed: int) -> Path:
    out = data.RUNS / plan.name / f"seed{seed}"
    files = [paths(plan.name)["train"]]
    model = learn_from(plan, seed, files, out / "imitation", None)
    for n in range(1, plan.rounds + 1):
        extra = out / f"dagger{n}" / "train.jsonl.gz"
        if not extra.exists():
            with lanes(plan.servers) as playing:
                # Every seed and round gets situations of its own.
                corrected(playing, model, extra, plan.step, (seed * plan.rounds + n - 1) * plan.episodes,
                          plan.episodes, plan.without)
        files.append(extra)
        model = learn_from(plan, seed, files, extra.parent, model)
    shutil.copyfile(model, out / "best.pt")
    return out / "best.pt"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True, help="directory in runs/ with the data of learn.collect")
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    parser.add_argument("--step", type=int, default=2, help="of learning task L1")
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--episodes", type=int, default=10_000, help="per round")
    parser.add_argument("--first-steps", type=int, default=15_000, help="of training on the script")
    parser.add_argument("--round-steps", type=int, default=8_000, help="of training per round")
    parser.add_argument("--round-rate", type=float, default=5e-4, help="lower: it goes on from what it knows")
    parser.add_argument("--check", type=int, default=40, help="validation seeds per fault to choose a model with")
    parser.add_argument("--without", nargs="*", choices=EVERY_FAULT, metavar="FAULT", default=[])
    parser.add_argument("--servers", type=int, default=MAX_SERVERS)
    parser.add_argument("--gpu-share", type=float, default=GPU_SHARE, help="of the time; 1 is without a limit")
    args = vars(parser.parse_args())
    chosen = args.pop("seeds")
    plan = Plan(**args)
    for seed in chosen:
        say(f"seed {seed}: {run(plan, seed)}")


if __name__ == "__main__":
    main()
