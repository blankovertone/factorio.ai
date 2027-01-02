"""The script as it is now answers the saved situations again, into new files.

    python -m learn.relabel --name l1-rules --old <runs>/l1 <runs>/l1-assemblers --plan
    python -m learn.relabel --name l1-rules --old <runs>/l1 <runs>/l1-assemblers

After a change of the script the old answers are wrong but the situations are still
good, and playing them again takes hours. The old directories are only read. The
result is runs/<name>/relabelled/<old directory>/..., with the same files in it and
beside each a .relabel.json that tells what changed. learn.maps --old goes on from there.

After an interruption the same command goes on where it was. It refuses to mix the
answers of two versions of the script.

This module must not import torch: every process it starts would load that too.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import os
import shutil
import sys
import time
from collections import Counter, deque
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from itertools import islice
from pathlib import Path
from typing import Any

import numpy as np

from game import chains
from learn.actions import same_effect
from tasks import episode, flow, line, parts, teacher
from tasks.episode import MATERIAL_COST, Action
from tasks.teacher import plan, script

RUNS = Path(__file__).resolve().parent.parent / "runs"
DIRECTORY = "relabelled"  # in runs/<name>
PARTS = ("train", "grass", "real", "assemblers", "parts", "drill", "chest", "obstacles", "validation")  # the names of files with situations
CHUNK = 250  # situations per piece: an interruption loses a few seconds
PROCESSES = max(1, min(16, (os.cpu_count() or 1) - 4))  # the rest is for the pc and the server Koen watches
# What decides the answer. Not all of tasks/: another text for the viewer changes nothing.
SCRIPT = hashlib.sha256(b"".join(Path(m.__file__).read_bytes() for m in (teacher, episode, flow, line, parts, chains))).hexdigest()
BELT = 1.5  # ore in a belt: tells which MATERIAL_COST the saved prices were made with
SAMPLE = 60  # situations per file, to estimate the time
# Measured: how much faster all processes together are than one that has the pc for itself.
TOGETHER = 0.5  # per process


def say(text: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {text}", flush=True)


def spread(work: Callable[[Any], Any], pieces: Iterable[Any], processes: int) -> Iterator[Any]:
    """The work for every piece, in order. Only a few pieces are in memory at the
    same time: a whole file is gigabytes of text."""
    pieces = iter(pieces)
    first = list(islice(pieces, 2))
    if len(first) < 2:  # starting processes would take far longer
        yield from map(work, first)
        return
    with ProcessPoolExecutor(processes) as pool:
        waiting = deque(pool.submit(work, p) for p in first)
        try:
            for piece in pieces:
                waiting.append(pool.submit(work, piece))
                if len(waiting) >= 3 * processes:
                    yield waiting.popleft().result()
            while waiting:
                yield waiting.popleft().result()
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)
            raise


def targets(old: Iterable[Path], seeds: Iterable[int], to: Path) -> dict[Path, Path]:
    """Every file with situations of these seeds, and of all seeds together, with
    the place where the new one comes."""
    old, found = list(old), {}
    if len({o.name for o in old}) < len(old):
        raise SystemExit("two old directories have the same name, their files would get mixed up")
    for o in old:
        if not o.is_dir():
            raise SystemExit(f"{o} does not exist")
        for top in (o, *(o / f"seed{s}" for s in seeds)):
            files = [p for p in (top.glob("*.jsonl.gz") if top == o else sorted(top.rglob("*.jsonl.gz")))
                     if p.name.removesuffix(".jsonl.gz") in PARTS]
            found |= {p: to / o.name / p.relative_to(o) for p in sorted(files)}
    if not found:
        raise SystemExit(f"no situations in {', '.join(map(str, old))}")
    return found


def about_file(target: Path) -> Path:
    return target.with_name(target.name.removesuffix(".jsonl.gz") + ".relabel.json")


def about(target: Path) -> dict | None:
    """What was done to make this file; None when it is not finished."""
    path = about_file(target)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() and target.exists() else None


def _origin(source: Path) -> dict:
    stat = source.stat()
    return {"source": str(source.resolve()), "size": stat.st_size, "modified": stat.st_mtime_ns, "script": SCRIPT}


def finished(source: Path, target: Path) -> bool:
    """Is it there, from this source and with this script? Another one is never
    used in silence, nor overwritten."""
    found = about(target)
    if found is None:
        if target.exists():
            raise SystemExit(f"{target} was not made by learn.relabel; choose another --name")
        return False
    if {k: found[k] for k in _origin(source)} != _origin(source):
        raise SystemExit(f"{target} has the answers of another script, or of another source; remove it or choose another --name")
    return True


def _same_but_answer(a: dict, b: dict) -> bool:
    return {k: v for k, v in a.items() if k != "answer"} == {k: v for k, v in b.items() if k != "answer"}


def _write(path: Path, content: bytes) -> None:
    unfinished = path.with_suffix(f".{os.getpid()}")
    unfinished.write_bytes(content)
    unfinished.replace(path)


def _gzipped(lines: list[str]) -> bytes:
    return gzip.compress("".join(lines).encode(), 3)


def _answer(piece: tuple[str, list[str]]) -> None:
    """One piece: its situations with new answers in <name>.gz, and the counts in <name>.json."""
    name, lines = Path(piece[0]), piece[1]
    kept, new, failed = [], [], []
    counts: dict[str, Counter] = {}
    kinds, steps, prices, seeds = Counter(), Counter(), Counter(), []
    for line in lines:
        row = json.loads(line)
        observation, before = row["observation"], Action(**row["answer"])
        count = counts.setdefault(f"step {row['step']} {row['fault']}", Counter(situations=0, changed=0, gave_up=0, failed=0))
        count["situations"] += 1
        steps[str(row["step"])] += 1
        prices[str(observation["prices"]["transport-belt"])] += 1
        seeds.append(row["seed"])
        try:
            action = script(observation)
            # "done" is also what the script says when it sees no way any more.
            gave_up = action.kind == "done" and plan(observation) is None
        except Exception as e:  # counted and kept apart, or one strange situation stops hours of work
            count["failed"] += 1
            failed.append(json.dumps(json.loads(line) | {"error": f"{type(e).__name__}: {e}"}) + "\n")
            continue
        count["gave_up"] += gave_up
        if not same_effect(observation, before, action):
            count["changed"] += 1
            kinds[f"{before.kind} -> {'gave up' if gave_up else action.kind}"] += 1
        kept.append(line)
        new.append(json.dumps(row | {"answer": asdict(action)}) + "\n")
    if not new:
        raise RuntimeError(f"the script fails on every situation of {name}, the first: {json.loads(failed[0])['error']}")
    _write(name.with_suffix(".gz"), _gzipped(new))
    # From the disk, so this finds a script that changes what it looks at as well as a bad write.
    written = gzip.decompress(name.with_suffix(".gz").read_bytes()).decode().splitlines()
    for a, b in zip(kept, written, strict=True):
        if not _same_but_answer(json.loads(a), json.loads(b)):
            raise RuntimeError(f"more than the answer changed in {name}")
    if failed:
        _write(name.with_suffix(".failed"), _gzipped(failed))
    # Last: with this file the piece is complete.
    _write(name.with_suffix(".json"), json.dumps({
        "counts": counts, "kinds": kinds, "steps": steps, "prices": prices, "seeds": [min(seeds), max(seeds)]}).encode())


def _pieces(source: Path, parts: Path, todo: list[int]) -> Iterator[tuple[str, list[str]]]:
    """Fills `todo` with how many pieces the source has, also those of before."""
    with gzip.open(source, "rt", encoding="utf-8") as f:
        for n, lines in enumerate(iter(lambda: list(islice(f, CHUNK)), [])):
            todo[0] = n + 1
            if not (parts / f"{n:06}.json").exists():
                yield str(parts / f"{n:06}"), lines


def relabel(source: Path, target: Path, processes: int = PROCESSES) -> dict:
    """Returns what is also written beside the target: the counts per fault."""
    if finished(source, target):
        say(f"{target}: done before")
        return about(target)
    origin, parts = _origin(source), target.with_suffix(".parts")
    parts.mkdir(parents=True, exist_ok=True)
    of = parts / "of"
    if of.exists() and json.loads(of.read_text(encoding="utf-8")) != origin:
        raise SystemExit(f"{parts} was made with another script or source; remove it to start again")
    of.write_text(json.dumps(origin), encoding="utf-8")
    number, before = [0], len(list(parts.glob("*.json")))
    begin = said = time.monotonic()
    for n, _ in enumerate(spread(_answer, _pieces(source, parts, number), processes), 1):
        if (now := time.monotonic()) - said > 30:
            said = now
            say(f"  {(before + n) * CHUNK} situations, {n * CHUNK / (now - begin):.0f} per second")
    result = _put_together(target, parts, number[0], origin)
    shutil.rmtree(parts)
    say(f"{target}: {result['situations']} situations in {time.monotonic() - begin:.0f} s")
    return result


def _put_together(target: Path, parts: Path, number: int, origin: dict) -> dict:
    counts: dict[str, Counter] = {}
    summed = {k: Counter() for k in ("kinds", "steps", "prices")}
    first, last = math.inf, 0
    for n in range(number):
        piece = json.loads((parts / f"{n:06}.json").read_bytes())
        for fault, count in piece["counts"].items():
            counts.setdefault(fault, Counter()).update(count)
        for k, total in summed.items():
            total.update(piece[k])
        first, last = min(first, piece["seeds"][0]), max(last, piece["seeds"][1])
    # gzip files behind each other are one gzip file.
    for ending, path in ((".gz", target), (".failed", target.with_name(target.name.removesuffix(".jsonl.gz") + ".failed.gz"))):
        found = [p for n in range(number) if (p := parts / f"{n:06}{ending}").exists()]
        if not found:
            continue
        whole = path.with_suffix(".whole")
        with open(whole, "wb") as f:
            for p in found:
                f.write(p.read_bytes())
        whole.replace(path)
    total = Counter()
    for count in counts.values():
        total.update(count)
    with gzip.open(target, "rt", encoding="utf-8") as f:
        lines = sum(1 for _ in f)
    if lines + total["failed"] != total["situations"]:
        raise RuntimeError(f"{target} has {lines} situations and {total['failed']} failed, of {total['situations']}")
    result = origin | {k: total[k] for k in ("situations", "changed", "gave_up", "failed")} | {
        "seeds": [first, last], **summed, "faults": dict(sorted(counts.items()))}
    _write(about_file(target), json.dumps(result, indent=1).encode())
    return result


def table(results: Iterable[dict]) -> str:
    """All files together, per fault."""
    faults: dict[str, Counter] = {}
    kinds: Counter = Counter()
    for r in results:
        kinds.update(r["kinds"])
        for fault, count in r["faults"].items():
            for name in (fault, "all"):
                faults.setdefault(name, Counter()).update(count)
    wide = max(map(len, faults)) + 1
    lines = [f"{'':<{wide}}{'situations':>11}{'changed':>10}{'':>7}{'gave up':>9}{'failed':>8}"]
    for name in (*sorted(f for f in faults if f != "all"), "all"):
        c = faults[name]
        lines.append(f"{name:<{wide}}{c['situations']:>11}{c['changed']:>10}{c['changed'] / c['situations']:>7.1%}{c['gave_up']:>9}{c['failed']:>8}")
    lines.append("what changed: " + (", ".join(f"{k} {n}" for k, n in kinds.most_common(12)) or "nothing"))
    return "\n".join(lines)


def warnings(results: Iterable[dict]) -> list[str]:
    results, found = list(results), []
    now = BELT * MATERIAL_COST
    if old := sorted({p for r in results for p in r["prices"] if not math.isclose(float(p), now)}):
        found.append(f"the saved situations say that a belt costs {', '.join(old)}, and now it is {now:g}: the script weighed "
                     "its ways with the old prices, and the network will see both")
    if n := sum(r["gave_up"] for r in results):
        found.append(f"in {n} situations the script sees no way any more and says \"done\"; they are kept, as when it is asked while playing")
    if n := sum(r["failed"] for r in results):
        found.append(f"on {n} situations the script failed; they are left out, and stand in the .failed.gz files with the error")
    return found


def situations_in(source: Path, target: Path | None = None) -> int:
    """How many, without reading the whole file when that is known already."""
    if target and (done := about(target)):
        return done["situations"]
    cache = source.with_name(source.name.removesuffix(".jsonl.gz") + ".npz")
    if cache.exists() and cache.stat().st_mtime > source.stat().st_mtime:
        with np.load(cache) as saved:
            return len(saved["arr_2"])  # one number per situation, see learn/data.py
    with gzip.open(source, "rt", encoding="utf-8") as f:
        return sum(1 for _ in f)


def per_second(source: Path, processes: int = PROCESSES) -> float:
    """An estimate for the script as it is now, from a few situations."""
    with gzip.open(source, "rt", encoding="utf-8") as f:
        rows = [json.loads(line)["observation"] for line in islice(f, 0, 20 * SAMPLE, 20)]
    begin = time.perf_counter()
    for observation in rows:
        try:
            script(observation)
        except Exception:  # relabel() counts them; here only the time matters
            pass
    return len(rows) / (time.perf_counter() - begin) * max(1.0, processes * TOGETHER)


def seconds(files: dict[Path, Path], processes: int = PROCESSES) -> float:
    """What is left to do."""
    return sum(situations_in(s) / per_second(s, processes) for s, t in files.items() if not finished(s, t))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True, help="directory in runs/ for the result")
    parser.add_argument("--old", type=Path, nargs="+", required=True, help="directories with data of before; only read")
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2], help="networks whose games are answered again")
    parser.add_argument("--processes", type=int, default=PROCESSES)
    parser.add_argument("--plan", action="store_true", help="only tell what it would do and how long that takes")
    args = parser.parse_args()
    files = targets(args.old, args.seeds, RUNS / args.name / DIRECTORY)
    if args.plan:
        for source, target in files.items():
            say(f"{source}: {situations_in(source)} situations{', done before' if finished(source, target) else ''}")
        say(f"{sum(map(situations_in, files))} situations, about {seconds(files, args.processes) / 60:.0f} minutes for what is left")
        return
    results = [relabel(source, target, args.processes) for source, target in files.items()]
    print(table(results))
    for text in warnings(results):
        say(f"WARNING: {text}")


if __name__ == "__main__":
    sys.exit(main())
