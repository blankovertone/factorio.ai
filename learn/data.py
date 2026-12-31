"""Situations on disk, and as batches for the network.

Observations and answers are kept as they are (compressed), not as numbers:
another encoding or list of actions then needs no new episodes, and a new version
of the script can answer the same situations again (`relabel`).
"""

from __future__ import annotations

import gzip
import hashlib
import json
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from itertools import islice
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch import Tensor

from learn import actions, encoding
from learn.actions import same_effect, to_label
from learn.encoding import encode
from learn.network import NAMES, to_fields
from learn.play import Played, is_model
from tasks import flow, parts
from tasks.episode import Action
from tasks.teacher import script

RUNS = Path(__file__).resolve().parent.parent / "runs"
CHUNK = 500  # lines per piece of work
PROCESSES = 8
# What was encoded by other code is encoded again.
ENCODING = hashlib.sha256(json.dumps(NAMES).encode() + b"".join(
    Path(m.__file__).read_bytes() for m in (encoding, actions, flow, parts))).hexdigest()


def write(path: Path, episodes: Iterable[Played]) -> int:
    """One line per decision. Returns how many."""
    path.parent.mkdir(parents=True, exist_ok=True)
    unfinished = path.with_suffix(".part")  # a stopped run must not look complete
    lines = 0
    with gzip.open(unfinished, "wt", encoding="utf-8", compresslevel=3) as f:
        for e in episodes:
            if e.job.product:  # steel and bricks are an exam (Koen)
                raise ValueError(f"{e.job.product} was asked for: that is never trained on")
            for observation, t in zip(e.observations, e.trace, strict=True):
                # What a network did: where the script disagrees there is most to learn.
                did = t["did"] if is_model(e.job.player) and not t["disturbed"] else None
                f.write(json.dumps({"seed": e.job.seed, "fault": e.fault, "step": e.job.step, "player": e.job.player,
                                    "did": did, "answer": t["script"], "observation": observation}) + "\n")
                lines += 1
    unfinished.replace(path)
    return lines


def read(path: Path) -> Iterator[dict]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        yield from map(json.loads, f)


@dataclass
class Samples:
    """Many encoded situations behind each other; `start[i]` is where i begins."""
    index: Tensor
    value: Tensor
    start: Tensor
    globals: Tensor
    label: Tensor
    differs: Tensor  # the network did something else here

    def __len__(self) -> int:
        return len(self.label)

    def to(self, device: str) -> Samples:
        return Samples(*(t.to(device) for t in vars(self).values()))

    def first(self, n: int) -> Samples:
        end = self.start[n]
        return Samples(self.index[:end], self.value[:end], self.start[:n + 1], self.globals[:n], self.label[:n],
                       self.differs[:n])

    def batch(self, chosen: Tensor) -> tuple[Tensor, Tensor, Tensor]:
        """field, globals and label of the chosen situations."""
        first, count = self.start[chosen], self.start[chosen + 1] - self.start[chosen]
        sample = torch.repeat_interleave(torch.arange(len(chosen), device=chosen.device), count)
        before = torch.cumsum(count, 0) - count
        at = first[sample] + torch.arange(len(sample), device=chosen.device) - before[sample]
        field = to_fields(self.index[at].long(), self.value[at], sample, len(chosen))
        return field, self.globals[chosen], self.label[chosen]


def _encode_lines(lines: list[str]) -> tuple[np.ndarray, ...]:
    rows = [json.loads(line) for line in lines]
    encoded = [encode(r["observation"]) for r in rows]
    return (np.concatenate([e.index for e in encoded]), np.concatenate([e.value for e in encoded]),
            np.array([len(e.index) for e in encoded]), np.stack([e.globals for e in encoded]),
            np.array([to_label(Action(**r["answer"])) for r in rows], np.int64),
            np.array([r["did"] is not None and not same_effect(r["observation"], Action(**r["did"]), Action(**r["answer"]))
                      for r in rows], bool))


def _relabel_lines(lines: list[str]) -> str:
    rows = [json.loads(line) for line in lines]
    return "".join(json.dumps(r | {"answer": asdict(script(r["observation"]))}) + "\n" for r in rows)


def _pieces(path: Path) -> Iterator[list[str]]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        while piece := list(islice(f, CHUNK)):
            yield piece


def _spread(work: Callable[[list[str]], Any], path: Path) -> Iterator[Any]:
    """The work for every piece of the file, in order."""
    pieces = list(_pieces(path))
    if len(pieces) == 1:  # starting processes would take far longer
        yield work(pieces[0])
        return
    with ProcessPoolExecutor(PROCESSES) as pool:
        yield from pool.map(work, pieces)


def join(parts: list[tuple[np.ndarray, ...]]) -> Samples:
    index, value, count, globals_, label, differs = (np.concatenate(p) for p in zip(*parts, strict=True))
    start = np.concatenate([[0], np.cumsum(count)])
    return Samples(*map(torch.from_numpy, (index, value, start, globals_, label, differs)))


def load(paths: list[Path]) -> Samples:
    """Encodes the files, and keeps the result beside each for the next time."""
    parts = []
    for path in paths:
        cache = path.with_name(path.name.removesuffix(".jsonl.gz") + ".npz")
        saved = np.load(cache) if cache.exists() and cache.stat().st_mtime > path.stat().st_mtime else None
        if saved is None or str(saved["encoding"]) != ENCODING:
            part = tuple(np.concatenate(p) for p in zip(*_spread(_encode_lines, path), strict=True))
            np.savez(cache, *part, encoding=ENCODING)
        else:
            part = tuple(saved[f"arr_{i}"] for i in range(6))
        parts.append(part)
    return join(parts)


def relabel(path: Path, target: Path) -> None:
    """The same situations with the answers of the script as it is now."""
    with gzip.open(target, "wt", encoding="utf-8", compresslevel=3) as f:
        f.writelines(_spread(_relabel_lines, path))
