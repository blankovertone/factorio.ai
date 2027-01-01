"""Learns to answer like the script.

    python -m learn.train --data runs/l1/train.jsonl.gz --validation runs/l1/validation.jsonl.gz --out runs/l1/try
    python -m learn.train ... --tiny 200     proof that it can learn anything at all

Writes log.jsonl and a few candidates, step1000.pt and so on. Agreement with the
script does not tell which one plays best: that is for learn.choose.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
from torch import Tensor

from learn import data
from learn.actions import DONE, TILES
from learn.collect import say
from learn.network import Network, Shape, choose, load, loss, save
from learn.pace import GPU_SHARE, Pace

BATCH = 256
CANDIDATES = 4
DIFFERS = 10.0  # a situation where the network disagreed comes up this much more often


@torch.inference_mode()
def agreement(net: Network, samples: data.Samples, pace: Pace, device: str = "cuda") -> dict[str, float]:
    """How often the network gives exactly the answer of the script, and where
    it differs. Only a helper number: there can be more than one good answer."""
    net.eval()
    total = {"loss": 0.0, "same": 0, "same_kind": 0, "same_where": 0}
    for chosen in torch.arange(len(samples), device=samples.label.device).split(1024):
        field, globals_, label = samples.batch(chosen)
        with torch.autocast(device, torch.bfloat16, enabled=device == "cuda"):
            answer = net(field, globals_)
        found = choose(answer)
        total["loss"] += loss(answer, label).item() * len(label)
        total["same"] += (found == label).all(1).sum().item()
        total["same_where"] += (found[:, 0] == label[:, 0]).sum().item()
        total["same_kind"] += (found[:, 0].clamp(max=DONE) // TILES == label[:, 0] // TILES).sum().item()
        pace.step()
    return {k: v / len(samples) for k, v in total.items()}


def train(samples: data.Samples, validation: data.Samples, out: Path, seed: int, steps: int, rate: float = 1e-3,
          start_from: Path | None = None, shape: Shape = Shape(), check_every: int = 500,
          gpu_share: float = GPU_SHARE, groups: list[int] | None = None, device: str = "cuda") -> list[Path]:
    """Returns the candidates, all from the second half of the training. `groups`:
    how many samples belong together; every group then comes up equally often. `device` "cpu" is far too slow for more
    than a trial."""
    torch.manual_seed(seed)
    out.mkdir(parents=True, exist_ok=True)
    samples, validation = samples.to(device), validation.to(device)
    net = load(start_from, device) if start_from else Network(shape).to(device)
    optimizer = torch.optim.AdamW(net.parameters(), rate, weight_decay=0.01)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, rate, total_steps=steps, pct_start=0.05)
    say(f"{sum(p.numel() for p in net.parameters())} weights, {len(samples)} situations, "
        f"{len(validation)} to validate, {steps} steps of {BATCH}")
    keep = {steps - i * (steps // 2 // CANDIDATES) for i in range(CANDIDATES)}
    candidates: list[Path] = []
    chance = chances(samples.differs, groups or [len(samples)])
    pace = Pace(gpu_share) if device == "cuda" else Pace(1)
    begin, summed = time.monotonic(), torch.zeros((), device=device)
    with open(out / "log.jsonl", "w", encoding="utf-8") as log:
        for step in range(1, steps + 1):
            net.train()
            field, globals_, label = samples.batch(draw(chance, BATCH))
            with torch.autocast(device, torch.bfloat16, enabled=device == "cuda"):
                answer = net(field, globals_)
            value = loss(answer, label)
            optimizer.zero_grad(set_to_none=True)
            value.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            optimizer.step()
            schedule.step()
            summed += value.detach()
            pace.step()
            if step in keep:
                candidates.append(out / f"step{step}.pt")
                save(net, candidates[-1], seed=seed, step=step)
            if step % check_every and step != steps:
                continue
            since = (step - 1) % check_every + 1
            line = {"step": step, "seconds": round(time.monotonic() - begin), "train_loss": summed.item() / since,
                    **agreement(net, validation, pace, device)}
            summed.zero_()
            if not np.isfinite(line["train_loss"]):
                raise RuntimeError(f"the loss is {line['train_loss']} at step {step}")
            log.write(json.dumps(line) + "\n")
            log.flush()
            say(" ".join(f"{k} {v:.4f}" if isinstance(v, float) else f"{k} {v}" for k, v in line.items()))
    return candidates


def chances(differs: Tensor, groups: list[int]) -> Tensor:
    """The running total of how often each situation should come up."""
    weights = torch.where(differs, DIFFERS, 1.0).double()
    return torch.cumsum(torch.cat([part / part.sum() for part in weights.split(groups)]), 0)


def draw(chance: Tensor, n: int) -> Tensor:
    """n situations; `chance` is the running total of their weights."""
    at = torch.rand(n, device=chance.device, dtype=torch.double) * chance[-1]
    return torch.searchsorted(chance, at, right=True).clamp(max=len(chance) - 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, nargs="+", required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--steps", type=int, default=15_000)
    parser.add_argument("--start-from", type=Path)
    parser.add_argument("--tiny", type=int, help="only this many situations, also to validate")
    parser.add_argument("--gpu-share", type=float, default=GPU_SHARE, help="of the time; 1 is without a limit")
    args = parser.parse_args()
    samples = data.load(args.data)
    if args.tiny:
        validation = samples = samples.first(args.tiny)
    else:
        validation = data.load([args.validation])
    candidates = train(samples, validation, args.out, args.seed, args.steps, start_from=args.start_from,
                 check_every=100 if args.tiny else 500, gpu_share=args.gpu_share)
    say(f"candidates: {', '.join(map(str, candidates))}")


if __name__ == "__main__":
    main()
