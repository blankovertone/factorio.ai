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

After a change of the script (see learn/relabel.py):

    python -m learn.relabel --name l1-rules --old <runs>/l1 <runs>/l1-assemblers
    python -m learn.maps --name l1-rules --old <runs>/l1 <runs>/l1-assemblers --rounds 1 --wide 0.5

Then it first learns the new answers to the old situations, as "round0", and only
plays after that: a network that still plays the old way does not show what comes
after an action of the new way. The network of before is there to compare with, and
cannot win. --wide gives the part of the new games around assemblers that has a wide
group in the way, where the network got stuck (F90); otherwise that is 1 in 8.
"""

from __future__ import annotations

import argparse
import shutil
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import torch

from learn import data, relabel, seeds
from learn.choose import choose
from learn.collect import paths, say
from learn.dagger import corrected
from learn.network import load as load_network
from learn.pace import GPU_SHARE
from learn.play import MAX_SERVERS, NOISE, Job, lanes
from learn.train import CANDIDATES, train
from tasks.faults import faults_in, generate
from tasks.lands import MAPS, load

STEPS = {"grass": 2, "real": 3, "assemblers": 5}  # of L1
# The DAgger seeds before it were used: 60 000 for the base, and the 54 000 after
# them were for the training on real maps with cliffs (F83).
FIRST = 120_000
# After a change of the script, or with --wide: every seed and round has a window of
# its own, whatever the other settings are, so seeds can be trained with separate
# commands. 120 000 to 168 000 were for the first training around assemblers (F87).
NEXT, WINDOW, MOST_ROUNDS = 200_000, 30_000, 3
WIDE = 6  # tiles of the line that are blocked; with 3 it goes well (F90)
TRY = 2_000  # seeds, to see how many have a wide group
# Measured on this pc with 5 and 8 servers, and with the whole graphics card. To choose a
# model the minutes after "done" are played as well.
COLLECTED_PER_SERVER, TESTED_PER_SERVER, SECONDS_PER_STEP = 1.2, 1.0, 0.065  # the first two per second
ENCODED_PER_SECOND = 4_000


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
    old: tuple[Path, ...] = ()  # directories of before a change of the script; then `base` is not used
    wide: float | None = None  # part of the assembler episodes; None: as the seeds come
    first: int = NEXT  # of the DAgger seeds, where the windows begin

    def start(self, seed: int) -> Path:
        """The network it goes on from: of the old directories the last one that has it."""
        found = [o / f"seed{seed}" / "best.pt" for o in self.old or [self.base]]
        return next((p for p in reversed(found) if p.exists()), found[-1])

    def again(self, chosen: list[int]) -> dict[Path, Path]:
        """The old files of these seeds, and where their new answers are."""
        return relabel.targets(self.old, chosen, data.RUNS / self.name / relabel.DIRECTORY)

    def files(self, seed: int) -> dict[str, list[Path]]:
        """What there is to learn from before it plays, per group."""
        found = {part: [] for part in STEPS}
        if not self.old:
            return found | {"grass": self.learned(seed)}
        for path in self.again([seed]).values():
            part = path.name.removesuffix(".jsonl.gz")
            if part != "validation":
                found["grass" if part == "train" else part].append(path)
        return found

    def validation_files(self) -> list[Path]:
        """Of the old directories."""
        return [p for p in self.again([]).values() if p.name == "validation.jsonl.gz"]

    def learned(self, seed: int) -> list[Path]:
        """What the base learned from."""
        return [self.base / "train.jsonl.gz", *sorted((self.base / f"seed{seed}").glob("dagger*/train.jsonl.gz"))]

    def episodes(self) -> dict[str, int]:
        """Of one round."""
        return {part: getattr(self, part) for part in STEPS}

    def seeds(self, seed: int, n: int) -> dict[str, Sequence[int]]:
        """The seeds to play in round n. Every seed and round gets situations of its own."""
        if not self.old and self.wide is None:
            size = sum(self.episodes().values())
            left = seeds.take(seeds.DAGGER, FIRST + (seed * self.rounds + n - 1) * size, size)
        else:
            left = self.window(seed, n)
        found = {}
        for part, episodes in self.episodes().items():
            if part == "assemblers" and self.wide is not None:
                found[part] = with_wide(left, episodes, self.wide)
            else:
                found[part] = seeds.take(left, 0, episodes)
                left = left[episodes:]
        return found

    def window(self, seed: int, n: int) -> range:
        if not 1 <= n <= MOST_ROUNDS:
            raise ValueError(f"at most {MOST_ROUNDS} rounds")
        window = seeds.take(seeds.DAGGER, self.first + (seed * MOST_ROUNDS + n - 1) * WINDOW, WINDOW)
        if window.stop > seeds.KOEN.start:
            raise ValueError(f"the seeds {window} are for the exercises of Koen")
        if window.stop > seeds.L2_DAGGER.start:
            raise ValueError(f"the seeds {window} are for learning task 2")
        return window

    def played(self) -> tuple[int, int]:
        """Episodes of one seed: to learn from, and to choose a model with."""
        faults = sum(len(faults_in(s)) for s in STEPS.values())
        models = self.rounds * (CANDIDATES + 2)
        if not self.old:
            models -= 1  # in the first round it starts from the base itself
        return self.rounds * sum(self.episodes().values()), models * self.check * faults

    def minutes(self) -> dict[str, float]:
        """Of one seed, without starting servers and preparing data."""
        learning, choosing = self.played()
        trainings = self.rounds + bool(self.old)
        return {"playing": learning / (COLLECTED_PER_SERVER * self.servers) / 60,
                "training": trainings * self.steps * SECONDS_PER_STEP / self.gpu_share / 60,
                "choosing": choosing / (TESTED_PER_SERVER * self.servers) / 60}

    def hours(self) -> float:
        return sum(self.minutes().values()) / 60


def is_wide(seed: int) -> bool:
    """Has this seed of step 5 a group of assemblers that is hard to get around?"""
    situation = generate(seed, step=STEPS["assemblers"])
    return situation.fault == "assembler_group" and len(situation.changes.remove) >= WIDE


def with_wide(which: range, count: int, share: float) -> list[int]:
    """The first seeds of this range that together have this share of wide groups.
    It only picks: every seed still gives the situation it always gave."""
    wanted = {True: round(count * share)}
    wanted[False] = count - wanted[True]
    chosen = []
    for seed in which:
        if len(chosen) == count:
            break
        if wanted[wide := is_wide(seed)]:
            wanted[wide] -= 1
            chosen.append(seed)
    if len(chosen) < count:
        raise ValueError(f"{which} has too few seeds for {count} episodes with {share:.0%} wide groups")
    return chosen


def check(plan: Plan, chosen: list[int]) -> None:
    """Everything it needs, before hours go into it."""
    if plan.old:
        check_old(plan, chosen)
    else:
        check_base(plan, chosen)
    if plan.old or plan.wide is not None:
        check_windows(plan, chosen)
    check_maps()


def check_maps() -> None:
    broken = []
    for number in (n for which in ("train", "validation") for n in MAPS[which][1]):
        try:
            load(number)
        except Exception as e:  # whatever is wrong with it, a server would stop on it
            broken.append(f"map {number}: {e}")
    load.cache_clear()
    if broken:
        raise SystemExit("maps that do not work:\n" + "\n".join(broken))


def check_base(plan: Plan, chosen: list[int]) -> None:
    for path in [plan.base / "validation.jsonl.gz", *(p for s in chosen for p in (plan.start(s), *plan.learned(s)))]:
        if not path.exists():
            raise SystemExit(f"{path} is missing")
    for seed in chosen:
        if len(plan.learned(seed)) == 1:
            raise SystemExit(f"{plan.base / f'seed{seed}'} has no games of the network (dagger*/train.jsonl.gz)")


def check_old(plan: Plan, chosen: list[int]) -> None:
    for seed in chosen:
        if not plan.start(seed).exists():
            raise SystemExit(f"{plan.start(seed)} is missing")
        load_network(plan.start(seed), "cpu")  # refuses one that was trained with other inputs or actions
    if not plan.validation_files():
        raise SystemExit("no validation.jsonl.gz in the old directories")
    groups = {path: STEPS[part] for seed in chosen for part, files in plan.files(seed).items() for path in files}
    for path, step in groups.items():
        if (made := relabel.about(path)) and [*made["steps"]] != [str(step)]:
            raise SystemExit(f"{path} has situations of steps {', '.join(made['steps'])}, its name says {step}")


def check_windows(plan: Plan, chosen: list[int]) -> None:
    """New games must not repeat what is in the old data."""
    done = [(path, made["seeds"]) for path in (plan.again(chosen).values() if plan.old else ()) if (made := relabel.about(path))]
    for seed in chosen:
        for n in range(1, plan.rounds + 1):
            window = plan.window(seed, n)
            for path, (least, most) in done:
                if least < window.stop and most >= window.start:
                    raise SystemExit(f"{path} has seeds {least} to {most}, and round {n} of seed {seed} would play from "
                                     f"{window.start}; choose another --first")
    if plan.wide is None:
        return
    if not 0 <= plan.wide <= 1:
        raise SystemExit("--wide is a part, from 0 to 1")
    room = WINDOW - plan.grass - plan.real
    natural = sum(map(is_wide, window[:TRY])) / TRY
    for share, comes in ((plan.wide, natural), (1 - plan.wide, 1 - natural)):
        if share * plan.assemblers > 0.9 * room * comes:
            raise SystemExit(f"a window of {WINDOW} seeds is too small for {plan.assemblers} episodes with {plan.wide:.0%} wide groups")


def not_relabelled(plan: Plan, chosen: list[int]) -> dict[Path, Path]:
    return {s: t for s, t in plan.again(chosen).items() if not relabel.finished(s, t)} if plan.old else {}


def describe(plan: Plan, chosen: list[int]) -> None:
    """Data, seeds, steps and time, for --plan."""
    total = 0.0
    if plan.old:
        files, missing = plan.again(chosen), not_relabelled(plan, chosen)
        total = relabel.seconds(missing) / 60
        say(f"new answers: {sum(relabel.situations_in(*f) for f in missing.items())} situations to do, "
            f"{sum(relabel.situations_in(*f) for f in files.items() if f[0] not in missing)} done before: about {total:.0f} minutes, once for all seeds")
    source = {t: s for s, t in plan.again(chosen).items()} if plan.old else {}
    encode = 0
    for seed in chosen:
        say(f"seed {seed}: starts from {plan.start(seed)}")
        for part, paths_ in plan.files(seed).items():
            count = sum(relabel.situations_in(source.get(p, p), p if p in source else None) for p in paths_)
            encode += count
            say(f"  {part}: {count} situations in {len(paths_)} files of before")
        if plan.old:
            say(f"  round 0: {plan.steps} steps on those, nothing is played")
        for n in range(1, plan.rounds + 1):
            if plan.wide is None:
                played = ", ".join(f"{part} {s[0]}-{s[-1]}" for part, s in plan.seeds(seed, n).items() if s)
            else:  # picking them takes a quarter of a minute per round
                window = plan.window(seed, n)
                played = (f"grass {plan.grass}, real {plan.real} and assemblers {plan.assemblers} ({plan.wide:.0%} wide groups), "
                          f"all from seeds {window[0]}-{window[-1]}")
            say(f"  round {n}: plays {played}; then {plan.steps} steps, and choosing")
        minutes = plan.minutes()
        say("  about " + ", ".join(f"{k} {m:.0f}" for k, m in minutes.items()) + f": {sum(minutes.values()):.0f} minutes")
        total += sum(minutes.values())
    total += encode / ENCODED_PER_SECOND / 60
    say(f"all together about {total / 60:.1f} hours, done around {time.strftime('%H:%M', time.localtime(time.time() + 60 * total))}")


def collect_validation(plan: Plan) -> Path:
    target = paths(plan.name)["validation"]
    if not target.exists():
        jobs = [Job(NOISE, seed, STEPS[part], test=False, keep=True) for part in ("real", "assemblers")
                for seed in seeds.take(seeds.VALIDATION, 0, plan.validation)]
        with lanes(plan.servers) as playing:
            data.write(target, playing.play(data.left(target, jobs), say))
    return target


def play_round(plan: Plan, seed: int, n: int, model: Path, out: Path, steps: dict[str, int] = STEPS) -> None:
    todo = [part for part in steps if not (out / f"{part}.jsonl.gz").exists()]
    if todo:
        chosen = plan.seeds(seed, n)
        with lanes(plan.servers) as playing:
            for part in todo:
                corrected(playing, model, out / f"{part}.jsonl.gz", steps[part], 0, len(chosen[part]), [], chosen[part])


def trained(out: Path, steps: int) -> list[Path]:
    """The candidates of a training that was finished before an interruption."""
    log = out / "log.jsonl"  # its last line is written after the last candidate
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    if not lines or not lines[-1].startswith(f'{{"step": {steps},'):
        return []
    return sorted(out.glob("step*.pt"), key=lambda p: int(p.stem.removeprefix("step")))


def fit(plan: Plan, seed: int, files: dict[str, list[Path]], validation: list[Path], start: Path, out: Path) -> list[Path]:
    if candidates := trained(out, plan.steps):
        return candidates
    groups = [data.load(f) for f in files.values() if f]
    candidates = train(data.together(groups), data.load(validation), out, seed, plan.steps, plan.rate, start,
                       gpu_share=plan.gpu_share, groups=[len(g) for g in groups])
    del groups  # a gigabyte or more, and choosing needs the memory for its lanes
    torch.cuda.empty_cache()
    return candidates


def learn_round(plan: Plan, seed: int, files: dict[str, list[Path]], validation: list[Path], start: Path,
                out: Path) -> Path:
    base = plan.start(seed)
    candidates = fit(plan, seed, files, validation, start, out)
    with lanes(plan.servers) as playing:
        # The model it started from takes part: a round can only help. So does the
        # base, or every round could lose a little more.
        return choose(playing, list(dict.fromkeys([base, start, *candidates])), out,
                      {s: faults_in(s) for s in STEPS.values()}, plan.check, base, floor_can_win=not plan.old)


def learn_again(plan: Plan, seed: int, files: dict[str, list[Path]], validation: list[Path], out: Path) -> None:
    """Only the new answers to the old situations. The last one is taken without
    playing: it only has to play the new way in the next round."""
    say(f"seed {seed}: learns the new answers")
    shutil.copyfile(fit(plan, seed, files, validation, plan.start(seed), out)[-1], out / "best.pt")


def run(plan: Plan, seed: int) -> Path:
    top = data.RUNS / plan.name / f"seed{seed}"
    model, files = plan.start(seed), plan.files(seed)
    if plan.old:
        validation = plan.validation_files()
        if not (top / "round0" / "best.pt").exists():
            learn_again(plan, seed, files, validation, top / "round0")
        model = top / "round0" / "best.pt"
    else:
        validation = [plan.base / "validation.jsonl.gz", collect_validation(plan)]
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
    parser.add_argument("--old", type=Path, nargs="+", default=[], metavar="DIR",
                        help="after a change of the script: the directories that were given to learn.relabel, instead of --base")
    parser.add_argument("--wide", type=float, help="part of the assembler episodes with a wide group in the way; "
                        "without it about 0.12, as the seeds come")
    parser.add_argument("--first", type=int, default=Plan.first, help="with --old or --wide: skip this many DAgger seeds")
    args = vars(parser.parse_args())
    chosen, only_plan = args.pop("seeds"), args.pop("plan")
    plan = Plan(**args | {"old": tuple(args["old"])})
    say(f"per seed {sum(plan.played())} episodes and {plan.rounds * plan.steps} training steps: about {plan.hours():.1f} hours")
    check(plan, chosen)
    if only_plan:
        describe(plan, chosen)
        return
    if missing := not_relabelled(plan, chosen):
        raise SystemExit(f"{len(missing)} files have no new answers yet, such as {next(iter(missing))}: first run "
                         f"python -m learn.relabel --name {plan.name} --old {' '.join(map(str, plan.old))} --seeds {' '.join(map(str, chosen))}")
    for seed in chosen:
        say(f"seed {seed}: {run(plan, seed)}")


if __name__ == "__main__":
    main()
