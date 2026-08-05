"""Random baseline per curriculum-taak.

Dit is de vloer waar elke policy overheen moet. Zolang je die niet kent,
weet je niet of een trainingsresultaat iets betekent.

Draai:  python scripts/baselines.py [--n-envs 512] [--episodes 12]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from factosim.sim import Config
from factosim.tasks import TASKS, ORE_PATCH


def run(n_envs=512, episodes=12, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for name, fn in TASKS.items():
        env = fn(Config(n_envs=n_envs, height=12, width=12,
                        ore_patch=ORE_PATCH, seed=seed))
        got = []
        for _ in range(episodes):
            env.reset()
            for _ in range(env.build_steps):
                _, _, _, info = env.step(env.random_actions(rng))
            got.append(info["produced"])
        g = np.concatenate(got)
        rows.append((name, float((g > 0).mean()), float(g.mean()), int(g.max())))
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--n-envs", type=int, default=512)
    p.add_argument("--episodes", type=int, default=12)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()

    print(f"{'taak':10s} {'kans op score':>14s} {'gem.':>8s} {'max':>6s}")
    for name, frac, mean, mx in run(a.n_envs, a.episodes, a.seed):
        print(f"{name:10s} {frac:13.3%} {mean:8.2f} {mx:6d}")


if __name__ == "__main__":
    main()
