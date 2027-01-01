"""Extra training on real maps (step 3 of L1), for networks that know the grass field.

    python -m learn.maps --seeds 0 1 2
    python -m learn.maps --plan        only tells what it would do and how long that takes

Every seed starts from its own runs/<base>/seed<n>/best.pt. In every round the
network plays on grass and on real maps, the script says for each situation what it
would have done, and the network learns from that and from all it learned before.
Grass and real maps come up equally often, though there is far more grass: or it
would forget the one or hardly learn the other. The best model is chosen on
validation seeds of both. Two faults at once are never trained on: that is a test.

What is finished is skipped, so the same command goes on after an interruption:
what was played stays, only a training and the choice after it start over.
The result is runs/<name>/seed<n>/best.pt.
"""

from __future__ import annotations

import argparse
import shutil
from dataclasses import dataclass
from pathlib import Path

from learn import data, seeds
from learn.choose import choose
from learn.collect import paths, say
from learn.dagger import corrected
from learn.pace import GPU_SHARE
from learn.play import MAX_SERVERS, NOISE, Job, lanes
from learn.train import CANDIDATES, train
from tasks.faults import faults_in
from tasks.lands import MAPS, load

GRASS, REAL = 2, 3  # steps of L1
FIRST = 60_000  # the DAgger seeds before it were used for the base
# Measured on this pc with 5 servers on cores 8 to 12, and with the graphics card at
# most 60% busy. To choose a model the minutes after "done" are played as well.
COLLECTED_PER_SECOND, TESTED_PER_SECOND, SECONDS_PER_STEP = 4.5, 3.0, 0.113


@dataclass(frozen=True)
class Plan:
    name: str = "l1-maps"
    base: Path = data.RUNS / "l1"
    rounds: int = 3
    grass: int = 2_000  # episodes per round
    real: int = 4_000
    steps: int = 8_000  # of training per round
    rate: float = 5e-4
    check: int = 20  # validation seeds per fault, on grass and on real maps
    validation: int = 500  # episodes on real maps, once, to follow the training with
    servers: int = MAX_SERVERS
    gpu_share: float = GPU_SHARE

    def start(self, seed: int) -> Path:
        return self.base / f"seed{seed}" / "best.pt"

    def learned(self, seed: int) -> list[Path]:
        """What the base learned from."""
        return [self.base / "train.jsonl.gz", *sorted((self.base / f"seed{seed}").glob("dagger*/train.jsonl.gz"))]

    def played(self) -> tuple[int, int]:
        """Episodes of one seed: to learn from, and to choose a model with."""
        faults = len(faults_in(GRASS)) + len(faults_in(REAL))
        return self.rounds * (self.grass + self.real), self.rounds * (CANDIDATES + 1) * self.check * faults

    def hours(self) -> float:
        """Of one seed, without starting servers and preparing data."""
        learning, choosing = self.played()
        return (learning / COLLECTED_PER_SECOND + choosing / TESTED_PER_SECOND
                + self.rounds * self.steps * SECONDS_PER_STEP) / 3600


def check(plan: Plan, chosen: list[int]) -> None:
    """Everything it needs, before hours go into it."""
    for path in [plan.base / "validation.jsonl.gz", *(p for s in chosen for p in (plan.start(s), *plan.learned(s)))]:
        if not path.exists():
            raise SystemExit(f"{path} is missing")
    for seed in chosen:
        if len(plan.learned(seed)) == 1:
            raise SystemExit(f"{plan.base / f'seed{seed}'} has no games of the network (dagger*/train.jsonl.gz)")
    broken = []
    for number in (n for which in ("train", "validation") for n in MAPS[which][1]):
        try:
            load(number)
        except Exception as e:  # whatever is wrong with it, a server would stop on it
            broken.append(f"map {number}: {e}")
    load.cache_clear()  # a gigabyte this process has no use for
    if broken:
        raise SystemExit("maps that do not work:\n" + "\n".join(broken))


def collect_validation(plan: Plan) -> Path:
    target = paths(plan.name)["validation"]
    if not target.exists():
        jobs = [Job(NOISE, seed, REAL, test=False, keep=True) for seed in seeds.take(seeds.VALIDATION, 0, plan.validation)]
        with lanes(plan.servers) as playing:
            data.write(target, playing.play(data.left(target, jobs), say))
    return target


def play_round(plan: Plan, seed: int, n: int, model: Path, out: Path) -> None:
    """Every seed and round gets situations of its own."""
    first = FIRST + (seed * plan.rounds + n - 1) * (plan.grass + plan.real)
    todo = [(out / "grass.jsonl.gz", GRASS, first, plan.grass), (out / "real.jsonl.gz", REAL, first + plan.grass, plan.real)]
    todo = [t for t in todo if not t[0].exists()]
    if todo:
        with lanes(plan.servers) as playing:
            for target, step, start, episodes in todo:
                corrected(playing, model, target, step, start, episodes, [])


def learn_round(plan: Plan, seed: int, grass: list[Path], real: list[Path], validation: list[Path], start: Path,
                out: Path) -> Path:
    groups = [data.load(grass), data.load(real)]
    candidates = train(data.together(groups), data.load(validation), out, seed, plan.steps, plan.rate, start,
                       gpu_share=plan.gpu_share, groups=[len(g) for g in groups])
    with lanes(plan.servers) as playing:
        # The model it started from takes part: a round can only help.
        return choose(playing, [start, *candidates], out, {s: faults_in(s) for s in (GRASS, REAL)}, plan.check)


def run(plan: Plan, seed: int) -> Path:
    top = data.RUNS / plan.name / f"seed{seed}"
    validation = [plan.base / "validation.jsonl.gz", collect_validation(plan)]
    model, grass, real = plan.start(seed), plan.learned(seed), []
    for n in range(1, plan.rounds + 1):
        out = top / f"round{n}"
        grass.append(out / "grass.jsonl.gz")
        real.append(out / "real.jsonl.gz")
        if (out / "best.pt").exists():
            say(f"{out}: done before")
        else:
            say(f"seed {seed}, round {n} of {plan.rounds}")
            play_round(plan, seed, n, model, out)
            learn_round(plan, seed, grass, real, validation, model, out)
        model = out / "best.pt"
    shutil.copyfile(model, top / "best.pt")
    return top / "best.pt"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    parser.add_argument("--plan", action="store_true", help="check what it needs and stop")
    parser.add_argument("--name", default=Plan.name, help="directory in runs/ for the result")
    parser.add_argument("--base", type=Path, default=Plan.base, help="directory with the trained networks and their data")
    parser.add_argument("--rounds", type=int, default=Plan.rounds)
    parser.add_argument("--grass", type=int, default=Plan.grass, help="episodes per round")
    parser.add_argument("--real", type=int, default=Plan.real, help="episodes per round")
    parser.add_argument("--steps", type=int, default=Plan.steps, help="of training per round")
    parser.add_argument("--check", type=int, default=Plan.check, help="validation seeds per fault to choose a model with")
    parser.add_argument("--servers", type=int, default=Plan.servers)
    parser.add_argument("--gpu-share", type=float, default=Plan.gpu_share, help="of the time; 1 is without a limit")
    args = vars(parser.parse_args())
    chosen, only_plan = args.pop("seeds"), args.pop("plan")
    plan = Plan(**args)
    say(f"per seed {sum(plan.played())} episodes and {plan.rounds * plan.steps} training steps: about {plan.hours():.1f} hours")
    check(plan, chosen)
    if only_plan:
        return
    for seed in chosen:
        say(f"seed {seed}: {run(plan, seed)}")


if __name__ == "__main__":
    main()
