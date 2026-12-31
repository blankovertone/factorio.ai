"""
Twee dingen die je VOOR het trainen wil weten:
  1. hoeveel env-ticks per seconde haal je
  2. wat scoort een agent die willekeurig bouwt (je vloer)

Draai:  python -m factosim.bench
"""

import time
import numpy as np
from .sim import Config
from .env import FactoEnv


def throughput(n_envs=1024, ticks=300, **kw):
    env = FactoEnv(Config(n_envs=n_envs, **kw))
    env.reset()
    env.sim.step(20)                      # warm-up
    t0 = time.perf_counter()
    env.sim.step(ticks)
    dt = time.perf_counter() - t0
    return n_envs * ticks / dt, dt


def random_baseline(n_envs=512, episodes=20, seed=0, **kw):
    env = FactoEnv(Config(n_envs=n_envs, seed=seed, **kw))
    rng = np.random.default_rng(seed)
    totals = []
    for _ in range(episodes):
        env.reset()
        ep = np.zeros(n_envs, np.float64)
        for _ in range(env.build_steps):
            _, r, _, info = env.step(env.random_actions(rng))
            ep += r
        totals.append(info["produced"])
    t = np.concatenate(totals)
    return {"mean": t.mean(), "p50": np.percentile(t, 50),
            "p99": np.percentile(t, 99), "max": t.max(),
            "frac_nonzero": (t > 0).mean()}


if __name__ == "__main__":
    for n in (64, 256, 1024, 4096):
        tps, dt = throughput(n_envs=n)
        print(f"n_envs={n:5d}  {tps/1e6:7.2f} M env-ticks/s   ({dt:.2f}s)")
    print()
    print("random baseline:", random_baseline())
