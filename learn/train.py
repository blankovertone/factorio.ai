"""Learns to answer like the script.

    python -m learn.train --data runs/step1/train.jsonl.gz --validation runs/step1/validation.jsonl.gz --out runs/step1/seed0
    python -m learn.train ... --tiny 200     proof that it can learn anything at all

Writes best.pt (the best on the validation situations), last.pt and log.jsonl.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch

from learn import data
from learn.actions import DONE, TILES
from learn.collect import say
from learn.network import Network, Shape, choose, load, loss, save

BATCH = 256


@torch.inference_mode()
def agreement(net: Network, samples: data.Samples) -> dict[str, float]:
    """How often the network gives exactly the answer of the script, and where
    it differs. Only a helper number: there can be more than one good answer."""
    net.eval()
    total = {"loss": 0.0, "same": 0, "same_kind": 0, "same_where": 0}
    for chosen in torch.arange(len(samples), device=samples.label.device).split(1024):
        field, globals_, label = samples.batch(chosen)
        with torch.autocast("cuda", torch.bfloat16):
            answer = net(field, globals_)
        found = choose(answer)
        total["loss"] += loss(answer, label).item() * len(label)
        total["same"] += (found == label).all(1).sum().item()
        total["same_where"] += (found[:, 0] == label[:, 0]).sum().item()
        total["same_kind"] += (found[:, 0].clamp(max=DONE) // TILES == label[:, 0] // TILES).sum().item()
    return {k: v / len(samples) for k, v in total.items()}


def train(samples: data.Samples, validation: data.Samples, out: Path, seed: int, steps: int, rate: float = 1e-3,
          start_from: Path | None = None, shape: Shape = Shape(), check_every: int = 500) -> dict[str, float]:
    """Returns the validation numbers of the model that was kept."""
    torch.manual_seed(seed)
    out.mkdir(parents=True, exist_ok=True)
    samples, validation = samples.to("cuda"), validation.to("cuda")
    net = load(start_from) if start_from else Network(shape).to("cuda")
    optimizer = torch.optim.AdamW(net.parameters(), rate, weight_decay=0.01)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, rate, total_steps=steps, pct_start=0.05)
    say(f"{sum(p.numel() for p in net.parameters())} weights, {len(samples)} situations, "
        f"{len(validation)} to validate, {steps} steps of {BATCH}")
    best: dict[str, float] = {}
    begin, summed = time.monotonic(), torch.zeros((), device="cuda")
    with open(out / "log.jsonl", "w", encoding="utf-8") as log:
        for step in range(1, steps + 1):
            net.train()
            field, globals_, label = samples.batch(torch.randint(len(samples), (BATCH,), device="cuda"))
            with torch.autocast("cuda", torch.bfloat16):
                answer = net(field, globals_)
            value = loss(answer, label)
            optimizer.zero_grad(set_to_none=True)
            value.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            optimizer.step()
            schedule.step()
            summed += value.detach()
            if step % check_every and step != steps:
                continue
            since = (step - 1) % check_every + 1
            line = {"step": step, "seconds": round(time.monotonic() - begin), "train_loss": summed.item() / since,
                    **agreement(net, validation)}
            summed.zero_()
            if not np.isfinite(line["train_loss"]):
                raise RuntimeError(f"the loss is {line['train_loss']} at step {step}")
            log.write(json.dumps(line) + "\n")
            log.flush()
            say(" ".join(f"{k} {v:.4f}" if isinstance(v, float) else f"{k} {v}" for k, v in line.items()))
            if not best or line["same"] > best["same"]:
                best = line
                save(net, out / "best.pt", seed=seed, **line)
    save(net, out / "last.pt", seed=seed, **line)
    return best


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, nargs="+", required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--steps", type=int, default=15_000)
    parser.add_argument("--start-from", type=Path)
    parser.add_argument("--tiny", type=int, help="only this many situations, also to validate")
    args = parser.parse_args()
    samples = data.load(args.data)
    if args.tiny:
        validation = samples = samples.first(args.tiny)
    else:
        validation = data.load([args.validation])
    best = train(samples, validation, args.out, args.seed, args.steps, start_from=args.start_from,
                 check_every=100 if args.tiny else 500)
    say(f"best: {best}")


if __name__ == "__main__":
    main()
