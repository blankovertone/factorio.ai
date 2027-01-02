"""Learning task 2, "build from nothing", steps 1 to 4, for a network that knows L1.

    python -m learn.nothing --base <runs>/l1-rules --seeds 0
    python -m learn.nothing --base <runs>/l1-rules --seeds 0 --plan     only tells what it would do

First the script shows how it builds, once for all seeds. The network goes on from
<base>/seed<n>/best.pt and learns those games together with everything it learned L1
from ("round0"). Then, in every round, it plays L2 and some of L1, the script says what
it would have done, and it learns from that and from all before (as in learn.maps).
Every step of L2, and grass, real maps and assemblers of L1, come up equally often.

The best model of a round is the one that builds most of L2 on validation seeds. The
network it started from plays along on L1: a model that loses more than 5% of the
fields of any fault of L1 against it cannot win (learn/choose.py). If that goes for all
of them, the best builder is taken with a WARNING, and "below_floor" in choice.json. The
network it started from never wins: it builds no plates.

The base is only read. What is finished is skipped, so the same command goes on after
an interruption. The result is runs/<name>/seed<n>/best.pt. Then, once:

    python -m learn.evaluate --step 8 --on test --players random script <best.pt>
"""

from __future__ import annotations

import argparse
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

import torch

from learn import data, maps, relabel, seeds
from learn.choose import choose
from learn.collect import paths, say
from learn.evaluate import kind_of
from learn.network import load as load_network
from learn.pace import GPU_SHARE
from learn.play import NOISE, Job, lanes
from learn.train import train
from tasks.faults import faults_in

L2_STEPS = {"parts": 6, "drill": 7, "chest": 8, "obstacles": 9}
STEPS = maps.STEPS | L2_STEPS
WINDOW = maps.WINDOW  # seeds that every seed and round has for itself
TRIED = 2  # the last models of a training; the others are hardly ever better, and each takes minutes to play
# For the estimate: episodes per server and second of every step, measured on 2027-01-01.
# L1 with 5 servers, L2 with one, 48 episodes each, while the pc was busy with a training.
SHOWN = {6: 3.5, 7: 1.5, 8: 1.27, 9: 0.62}
PLAYED = {2: 2.1, 3: 1.7, 5: 0.78, 6: 2.1, 7: 0.78, 8: 1.3, 9: 0.44}
TESTED = {2: 1.5, 3: 1.2, 5: 1.2, 6: 1.46, 7: 0.63, 8: 1.0, 9: 0.48}  # with the minutes after "done"
PREPARE = 2.0  # minutes per stage, to start the servers and to encode what was played


@dataclass(frozen=True)
class Plan:
    base: Path
    name: str = "l2"
    more: tuple[Path, ...] = ()  # other directories with data that the base learned from
    rounds: int = 2
    shown: dict[str, int] = field(default_factory=lambda: {"parts": 1_500, "drill": 1_500, "chest": 2_000, "obstacles": 2_500})
    played: dict[str, int] = field(default_factory=lambda: {"grass": 500, "real": 500, "assemblers": 500,
                                                            "parts": 750, "drill": 750, "chest": 1_000, "obstacles": 1_500})
    steps: int = 8_000  # of training, in round0 and in every round
    rate: float = 5e-4
    check: int = 60  # validation seeds per fault
    check_building: int = 120  # the same for `only_drill` and `only_chest`, that are a whole step each
    check_obstacles: int = 40  # and for the six of step 9, that take longest
    validation: int = 200  # episodes of each step of L2, to follow the training with
    servers: int = 5
    gpu_share: float = GPU_SHARE
    device: str = "cuda"

    def start(self, seed: int) -> Path:
        return self.base / f"seed{seed}" / "best.pt"

    def sources(self) -> list[Path]:
        """Where the games of L1 are: in the base, and what learn.relabel made for it."""
        again = self.base / relabel.DIRECTORY
        return [self.base, *(sorted(p for p in again.iterdir() if p.is_dir()) if again.is_dir() else []), *self.more]

    def _l1(self, seed: int) -> list[Path]:
        return [p for top in self.sources() for where, found in ((top, top.glob), (top / f"seed{seed}", (top / f"seed{seed}").rglob))
                for p in sorted(found("*.jsonl.gz")) if p.name.removesuffix(".jsonl.gz") in relabel.PARTS]

    def l1_files(self, seed: int) -> dict[str, list[Path]]:
        found: dict[str, list[Path]] = {part: [] for part in maps.STEPS}
        for path in self._l1(seed):
            part = path.name.removesuffix(".jsonl.gz")
            if part != "validation":
                found["grass" if part == "train" else part].append(path)
        return found

    def l1_validation(self, seed: int) -> list[Path]:
        return [p for p in self._l1(seed) if p.name == "validation.jsonl.gz"]

    def shown_file(self, part: str) -> Path:
        return data.RUNS / self.name / f"{part}.jsonl.gz"

    def caches(self) -> Path:
        return data.RUNS / self.name / "encoded"

    def window(self, seed: int, n: int) -> range:
        if not 1 <= n <= maps.MOST_ROUNDS:
            raise ValueError(f"at most {maps.MOST_ROUNDS} rounds")
        return seeds.take(seeds.L2_DAGGER, (seed * maps.MOST_ROUNDS + n - 1) * WINDOW, WINDOW)

    def seeds(self, seed: int, n: int) -> dict[str, range]:
        return _in_turn(self.window(seed, n), self.played)

    def counts(self) -> dict[int, int]:
        """Seeds per fault to choose a model with."""
        return {step: {"drill": self.check_building, "chest": self.check_building, "obstacles": self.check_obstacles}.get(part, self.check)
                for part, step in STEPS.items()}

    def minutes(self) -> dict[str, float]:
        """Of one seed. Showing is done once, for all seeds."""
        def lasts(episodes: dict[int, int], speed: dict[int, float]) -> float:
            return sum(n / speed[step] for step, n in episodes.items()) / self.servers / 60
        shown, played = ({STEPS[part]: n for part, n in e.items()} for e in (self.shown, self.played))
        tested = {step: n * len(faults_in(step)) for step, n in self.counts().items()}
        # In every round the base, the one it started from (not in the first) and the new ones.
        models = self.rounds * (TRIED + 2) - 1
        return {"showing": lasts(shown, SHOWN) + lasts(dict.fromkeys(SHOWN, self.validation), SHOWN) + PREPARE,
                "playing": self.rounds * (lasts(played, PLAYED) + PREPARE),
                "training": (1 + self.rounds) * self.steps * maps.SECONDS_PER_STEP / self.gpu_share / 60,
                "choosing": models * lasts(tested, TESTED) + self.rounds * PREPARE}


def _in_turn(which: range, parts: dict[str, int]) -> dict[str, range]:
    """Seeds of its own for every part."""
    found, first = {}, 0
    for part, count in parts.items():
        found[part] = seeds.take(which, first, count)
        first += count
    return found


def check(plan: Plan, chosen: list[int]) -> None:
    """Everything it needs, before hours go into it."""
    if plan.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("there is no graphics card here")
    for seed in chosen:
        if not plan.start(seed).exists():
            raise SystemExit(f"{plan.start(seed)} is missing")
        load_network(plan.start(seed), "cpu")  # refuses one that was trained with other inputs or actions
        if missing := [part for part, files in plan.l1_files(seed).items() if not files]:
            raise SystemExit(f"no situations of L1 to go on with for {', '.join(missing)} in {', '.join(map(str, plan.sources()))}: "
                             "it would forget those; name their directory with --more")
        if not plan.l1_validation(seed):
            raise SystemExit(f"no validation.jsonl.gz of L1 in {', '.join(map(str, plan.sources()))}")
        for n in range(1, plan.rounds + 1):
            plan.seeds(seed, n)
    if plan.name == plan.base.name and data.RUNS.resolve() == plan.base.resolve().parent:
        raise SystemExit("the result would come into the base; choose another --name")
    maps.check_maps()


def answers_of_before(plan: Plan, chosen: list[int]) -> list[Path]:
    """Files of L1 with the answers of another script than the one that will teach L2."""
    return sorted({p for s in chosen for files in plan.l1_files(s).values() for p in files
                   if (made := relabel.about(p)) and made["script"] != relabel.SCRIPT})


def describe(plan: Plan, chosen: list[int]) -> None:
    """Data, seeds, steps and time, for --plan."""
    say(f"the script shows, once for all seeds: {', '.join(f'{part} {n}' for part, n in plan.shown.items())} episodes")
    for seed in chosen:
        say(f"seed {seed}: starts from {plan.start(seed)}")
        for part, files in plan.l1_files(seed).items():
            say(f"  {part} of L1: {len(files)} files of before")
        say(f"  round 0: {plan.steps} steps on those and on what the script shows")
        for n in range(1, plan.rounds + 1):
            played = ", ".join(f"{part} {len(s)}" for part, s in plan.seeds(seed, n).items())
            say(f"  round {n}: plays {played}, from seeds {plan.window(seed, n)[0]} on; then {plan.steps} steps, and choosing")


def estimate(plan: Plan, chosen: list[int]) -> None:
    minutes = plan.minutes()
    total = minutes["showing"] + len(chosen) * (sum(minutes.values()) - minutes["showing"])
    say("about " + ", ".join(f"{k} {m:.0f}" for k, m in minutes.items()) + f" minutes; for {len(chosen)} seeds together "
        f"{total / 60:.1f} hours, done around {time.strftime('%H:%M', time.localtime(time.time() + 60 * total))}")


def show(plan: Plan) -> None:
    """The script plays, now and then disturbed, once for all seeds."""
    shown = _in_turn(seeds.L2_TRAIN, plan.shown)
    followed = _in_turn(seeds.L2_VALIDATION, dict.fromkeys(L2_STEPS, plan.validation))
    jobs = {plan.shown_file(part): [Job(NOISE, s, L2_STEPS[part], test=False, keep=True) for s in which] for part, which in shown.items()}
    jobs[paths(plan.name)["validation"]] = [Job(NOISE, s, L2_STEPS[part], test=False, keep=True) for part, which in followed.items() for s in which]
    todo = {path: wanted for path, wanted in jobs.items() if not path.exists()}
    if not todo:
        return
    with lanes(plan.servers) as playing:
        for path, wanted in todo.items():
            say(f"the script shows {path.name.removesuffix('.jsonl.gz')}")
            data.write(path, playing.play(data.left(path, wanted), say))


def fit(plan: Plan, seed: int, files: dict[str, list[Path]], start: Path, out: Path) -> list[Path]:
    if candidates := maps.trained(out, plan.steps):
        return candidates
    groups = [data.load(f, plan.caches()) for f in files.values() if f]
    validation = data.load([*plan.l1_validation(seed), paths(plan.name)["validation"]], plan.caches())
    candidates = train(data.together(groups), validation, out, seed, plan.steps, plan.rate, start,
                       gpu_share=plan.gpu_share, groups=[len(g) for g in groups], device=plan.device)
    del groups  # a gigabyte or more, and choosing needs the memory for its lanes
    if plan.device == "cuda":
        torch.cuda.empty_cache()
    return candidates


def pick(plan: Plan, seed: int, start: Path | None, candidates: list[Path], out: Path) -> Path:
    base = plan.start(seed)
    with lanes(plan.servers) as playing:
        return choose(playing, [base, *([start] if start else []), *candidates[-TRIED:]], out,
                      {s: faults_in(s) for s in STEPS.values()}, plan.counts(), base, floor_can_win=False,
                      by=L2_STEPS.values(), also=kind_of)


def run(plan: Plan, seed: int) -> Path:
    top = data.RUNS / plan.name / f"seed{seed}"
    files = plan.l1_files(seed) | {part: [plan.shown_file(part)] for part in L2_STEPS}
    show(plan)
    first = top / "round0"
    if not (first / "best.pt").exists():
        say(f"seed {seed}: learns from the script")
        # The last one, without playing: in the next round it shows what it can do.
        shutil.copyfile(fit(plan, seed, files, plan.start(seed), first)[-1], first / "best.pt")
    model = first / "best.pt"
    for n in range(1, plan.rounds + 1):
        out = top / f"round{n}"
        for part in STEPS:
            files[part].append(out / f"{part}.jsonl.gz")
        if (out / "best.pt").exists():
            say(f"{out}: done before")
        else:
            say(f"seed {seed}, round {n} of {plan.rounds}")
            maps.play_round(plan, seed, n, model, out, STEPS)
            candidates = fit(plan, seed, files, model, out)
            pick(plan, seed, model if n > 1 else None, candidates, out)
        model = out / "best.pt"
    shutil.copyfile(model, top / "best.pt")
    return top / "best.pt"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", type=Path, required=True, help="directory of the run that learned L1, with seed<n>/best.pt and its data")
    parser.add_argument("--more", type=Path, nargs="+", default=[], metavar="DIR", help="other directories with what the base learned from")
    parser.add_argument("--name", default=Plan.name, help="directory in runs/ for the result")
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    parser.add_argument("--plan", action="store_true", help="check what it needs and stop")
    parser.add_argument("--rounds", type=int, default=Plan.rounds)
    parser.add_argument("--steps", type=int, default=Plan.steps, help="of training per round")
    parser.add_argument("--size", type=float, default=1.0, help="part of the usual number of episodes, to show and to play")
    parser.add_argument("--check", type=int, default=Plan.check, help="validation seeds per fault to choose a model with")
    parser.add_argument("--check-building", type=int, default=Plan.check_building, help="the same where a step has one fault only")
    parser.add_argument("--check-obstacles", type=int, default=Plan.check_obstacles, help="the same for the obstacles, that take longest")
    parser.add_argument("--validation", type=int, default=Plan.validation, help="episodes of each step of L2 to follow the training with")
    parser.add_argument("--servers", type=int, default=Plan.servers)
    parser.add_argument("--gpu-share", type=float, default=Plan.gpu_share, help="of the time; 1 is without a limit")
    parser.add_argument("--device", choices=("cuda", "cpu"), default=Plan.device, help="cpu is only for a trial")
    args = vars(parser.parse_args())
    chosen, only_plan, size = args.pop("seeds"), args.pop("plan"), args.pop("size")
    plan = Plan(**args | {"more": tuple(args["more"])})
    plan = Plan(**vars(plan) | {k: {part: max(1, round(n * size)) for part, n in getattr(plan, k).items()} for k in ("shown", "played")})
    estimate(plan, chosen)
    check(plan, chosen)
    if before := answers_of_before(plan, chosen):
        say(f"{len(before)} files of L1 have the answers of another version of the script, such as {before[0]}")
    if only_plan:
        describe(plan, chosen)
        return
    for seed in chosen:
        say(f"seed {seed}: {run(plan, seed)}")


if __name__ == "__main__":
    main()
