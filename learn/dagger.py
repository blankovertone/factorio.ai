"""The network plays, the script says for every situation what it would have
done, and the network learns from that as well (DAgger).

    python -m learn.dagger --name step1 --model runs/step1/seed0/best.pt --out runs/step1/seed0 --rounds 2

Imitation alone only shows situations the script gets into. Here come the ones
that follow from the network's own mistakes. In half of the episodes it starts
after a few random actions, or a good network would show almost nothing new.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from learn import data, seeds
from learn.collect import paths, say
from learn.evaluate import evaluate, faults_of, table
from learn.play import Job, Lanes, lanes
from learn.train import train
from tasks.faults import NAMES, generate

DISTURB = 5


def corrected(playing: Lanes, model: Path, target: Path, step: int, first: int, episodes: int,
              without: list[str]) -> int:
    jobs = [Job(str(model), seed, step, test=False, keep=True, disturb=seed % 2 * DISTURB) for seed in seeds.take(seeds.DAGGER, first, episodes)
            if generate(seed, step=step).fault not in without]
    differ = decisions = 0

    def counted():
        nonlocal differ, decisions
        for e in playing.play(jobs, say):
            mine = [t["same"] for t in e.trace if not t["disturbed"]]
            differ += mine.count(False)
            decisions += len(mine)
            yield e
    data.write(target, counted())
    say(f"{decisions} decisions of the network in {len(jobs)} episodes; the script disagrees with {differ}")
    return decisions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True, help="directory in runs/ with the data of learn.collect")
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--episodes", type=int, default=10_000, help="per round")
    parser.add_argument("--steps", type=int, default=8_000, help="of training, per round")
    parser.add_argument("--rate", type=float, default=5e-4, help="lower than at first: it goes on from what it knows")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--step", type=int, default=1, help="of learning task L1")
    parser.add_argument("--check", type=int, default=50, help="validation seeds per fault after every round")
    parser.add_argument("--without", nargs="*", choices=NAMES, default=[])
    parser.add_argument("--servers", type=int, default=8)
    args = parser.parse_args()
    files, model = [paths(args.name)["train"]], args.model
    for n in range(1, args.rounds + 1):
        out = args.out / f"dagger{n}"
        extra = out / "train.jsonl.gz"
        # Fresh servers every round: none stand idle while the network trains.
        with lanes(args.servers) as playing:
            # Every seed and round gets situations of its own.
            first = (args.seed * args.rounds + n - 1) * args.episodes
            corrected(playing, model, extra, args.step, first, args.episodes, args.without)
        files.append(extra)
        train(data.load(files), data.load([paths(args.name)["validation"]]), out, args.seed, args.steps, args.rate,
              start_from=model)
        model = out / "best.pt"
        with lanes(args.servers) as playing:
            episodes = evaluate(playing, [str(model)], args.step, seeds.VALIDATION, args.check,
                                faults_of(args.step, args.without))
        say(f"round {n}\n{table(episodes, [str(model)])}")


if __name__ == "__main__":
    main()
