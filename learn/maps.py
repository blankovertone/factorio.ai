"""Extra training on real maps (step 3 of L1) and around assemblers of somebody
else (step 5), for networks that know the grass field.

    python -m learn.maps --seeds 0 1 2
    python -m learn.maps --plan        only tells what it would do and how long that takes

Every seed starts from its own runs/<base>/seed<n>/best.pt. In every round the
network plays all three, the script says for each situation what it would have
done, and the network learns from that and from all it learned before. The three
come up equally often, though there is far more grass: or it would forget the one
or hardly learn the others. The best model is chosen on validation seeds of all
three, and may not be clearly worse than runs/<base> at any fault. Two faults at
once are never trained on: that is a test.

What is finished is skipped, so the same command goes on after an interruption:
what was played stays, and only a training that was not finished starts over.
The result is runs/<name>/seed<n>/best.pt.
"""

from __future__ import annotations

import argparse
import shutil
from dataclasses import dataclass
from pathlib import Path

import torch

from learn import data, seeds
from learn.choose import choose
from learn.collect import paths, say
from learn.dagger import corrected
from learn.pace import GPU_SHARE
from learn.play import MAX_SERVERS, NOISE, Job, lanes
from learn.train import CANDIDATES, train
from tasks.faults import faults_in
from tasks.lands import MAPS, load

STEPS = {"grass": 2, "real": 3, "assemblers": 5}  # of L1
# The DAgger seeds before it were used: 60 000 for the base, and the 54 000 after
# them were for the training on real maps with cliffs (F83).
FIRST = 120_000
# Measured on this pc with 5 servers, and with the whole graphics card. To choose a
# model the minutes after "done" are played as well.
COLLECTED_PER_SECOND, TESTED_PER_SECOND, SECONDS_PER_STEP = 6, 5, 0.065


@dataclass(frozen=True)
class Plan:
    name: str = "l1-assemblers"
    base: Path = data.RUNS / "l1"
    rounds: int = 2
    grass: int = 2_000  # episodes per round
    real: int = 3_000
    assemblers: int = 3_000
    steps: int = 8_000  # of training per round
    rate: float = 5e-4
    check: int = 60  # validation seeds per fault; 20 missed a fault that got worse (F83)
    validation: int = 500  # episodes of each new step, once, to follow the training with
    servers: int = MAX_SERVERS
    gpu_share: float = GPU_SHARE

    def start(self, seed: int) -> Path:
        return self.base / f"seed{seed}" / "best.pt"

    def learned(self, seed: int) -> list[Path]:
        """What the base learned from."""
        return [self.base / "train.jsonl.gz", *sorted((self.base / f"seed{seed}").glob("dagger*/train.jsonl.gz"))]

    def episodes(self) -> dict[str, int]:
        """Of one round."""
        return {part: getattr(self, part) for part in STEPS}

    def played(self) -> tuple[int, int]:
        """Episodes of one seed: to learn from, and to choose a model with."""
        faults = sum(len(faults_in(s)) for s in STEPS.values())
        models = self.rounds * (CANDIDATES + 2) - 1  # in the first round it starts from the base itself
        return self.rounds * sum(self.episodes().values()), models * self.check * faults

    def hours(self) -> float:
        """Of one seed, without starting servers and preparing data."""
        learning, choosing = self.played()
        return (learning / COLLECTED_PER_SECOND + choosing / TESTED_PER_SECOND
                + self.rounds * self.steps * SECONDS_PER_STEP / self.gpu_share) / 3600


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
    load.cache_clear()
    if broken:
        raise SystemExit("maps that do not work:\n" + "\n".join(broken))


def collect_validation(plan: Plan) -> Path:
    target = paths(plan.name)["validation"]
    if not target.exists():
        jobs = [Job(NOISE, seed, STEPS[part], test=False, keep=True) for part in ("real", "assemblers")
                for seed in seeds.take(seeds.VALIDATION, 0, plan.validation)]
        with lanes(plan.servers) as playing:
            data.write(target, playing.play(data.left(target, jobs), say))
    return target


def play_round(plan: Plan, seed: int, n: int, model: Path, out: Path) -> None:
    """Every seed and round gets situations of its own."""
    first = FIRST + (seed * plan.rounds + n - 1) * sum(plan.episodes().values())
    todo = []
    for part, episodes in plan.episodes().items():
        if not (target := out / f"{part}.jsonl.gz").exists():
            todo.append((target, STEPS[part], first, episodes))
        first += episodes
    if todo:
        with lanes(plan.servers) as playing:
            for target, step, start, episodes in todo:
                corrected(playing, model, target, step, start, episodes, [])


def trained(out: Path, steps: int) -> list[Path]:
    """The candidates of a training that was finished before an interruption."""
    log = out / "log.jsonl"  # its last line is written after the last candidate
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    if not lines or not lines[-1].startswith(f'{{"step": {steps},'):
        return []
    return sorted(out.glob("step*.pt"), key=lambda p: int(p.stem.removeprefix("step")))


def learn_round(plan: Plan, seed: int, files: dict[str, list[Path]], validation: list[Path], start: Path,
                out: Path) -> Path:
    base = plan.start(seed)
    if not (candidates := trained(out, plan.steps)):
        groups = [data.load(f) for f in files.values()]
        candidates = train(data.together(groups), data.load(validation), out, seed, plan.steps, plan.rate, start,
                           gpu_share=plan.gpu_share, groups=[len(g) for g in groups])
        del groups  # a gigabyte or more, and choosing needs the memory for its lanes
        torch.cuda.empty_cache()
    with lanes(plan.servers) as playing:
        # The model it started from takes part: a round can only help. So does the
        # base, or every round could lose a little more.
        return choose(playing, list(dict.fromkeys([base, start, *candidates])), out,
                      {s: faults_in(s) for s in STEPS.values()}, plan.check, base)


def run(plan: Plan, seed: int) -> Path:
    top = data.RUNS / plan.name / f"seed{seed}"
    validation = [plan.base / "validation.jsonl.gz", collect_validation(plan)]
    model, files = plan.start(seed), {part: [] for part in STEPS}
    files["grass"] += plan.learned(seed)
    for n in range(1, plan.rounds + 1):
        out = top / f"round{n}"
        for part in STEPS:
            files[part].append(out / f"{part}.jsonl.gz")
        if (out / "best.pt").exists():
            say(f"{out}: done before")
        else:
            say(f"seed {seed}, round {n} of {plan.rounds}")
            play_round(plan, seed, n, model, out)
            learn_round(plan, seed, files, validation, model, out)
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
    parser.add_argument("--assemblers", type=int, default=Plan.assemblers, help="episodes per round")
    parser.add_argument("--steps", type=int, default=Plan.steps, help="of training per round")
    parser.add_argument("--check", type=int, default=Plan.check, help="validation seeds per fault to choose a model with")
    parser.add_argument("--validation", type=int, default=Plan.validation, help="episodes of each new step to follow the training with")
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
