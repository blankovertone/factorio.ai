"""The script plays, now and then disturbed by random actions, and tells for
every situation what it would do.

    python -m learn.collect --name step1 --step 1 --train 30000 --validation 2000
    python -m learn.collect --name step1 --relabel    new script, same situations

Without the disturbances the network only sees tidy situations, and has no idea
what to do after its own first mistake.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from learn import data, seeds
from learn.play import MAX_SERVERS, NOISE, Job, lanes
from tasks.faults import NAMES, generate


def say(text: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {text}", flush=True)


def paths(name: str) -> dict[str, Path]:
    return {part: data.RUNS / name / f"{part}.jsonl.gz" for part in ("train", "validation")}


def collect(name: str, step: int, episodes: dict[str, int], servers: int, without: list[str]) -> None:
    ranges = {"train": seeds.TRAIN, "validation": seeds.VALIDATION}
    with lanes(servers) as playing:
        for part, count in episodes.items():
            start = time.monotonic()
            jobs = [Job(NOISE, seed, step, test=False, keep=True) for seed in seeds.take(ranges[part], 0, count)
                    if generate(seed, step=step).fault not in without]
            lines = data.write(paths(name)[part], playing.play(jobs, say))
            say(f"{part}: {lines} situations from {len(jobs)} episodes in {time.monotonic() - start:.0f} s")


def relabel(name: str) -> None:
    for path in paths(name).values():
        new = path.with_suffix(".new")
        data.relabel(path, new)
        new.replace(path)
        say(f"{path}: answered again")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True, help="directory in runs/")
    parser.add_argument("--step", type=int, default=2, help="of learning task L1")
    parser.add_argument("--train", type=int, default=30_000, help="episodes")
    parser.add_argument("--validation", type=int, default=2_000, help="episodes")
    parser.add_argument("--servers", type=int, default=MAX_SERVERS)
    parser.add_argument("--without", nargs="*", choices=NAMES, default=[], help="skip seeds with these faults")
    parser.add_argument("--relabel", action="store_true")
    args = parser.parse_args()
    if args.relabel:
        relabel(args.name)
    else:
        collect(args.name, args.step, {"train": args.train, "validation": args.validation}, args.servers,
                args.without)


if __name__ == "__main__":
    main()
