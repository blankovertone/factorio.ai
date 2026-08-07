"""Random baseline per trede van de basisladder.

Dit is de vloer waar elke policy overheen moet. Zolang je die niet kent,
weet je niet of een trainingsresultaat iets betekent.

Draai:
    python scripts/baselines.py                    # alle tredes, parallel
    python scripts/baselines.py --task B.001 B.002 # een selectie
    python scripts/baselines.py --jobs 1           # serieel, om te vergelijken
    python scripts/baselines.py --episodes 40 --n-envs 1024   # nauwkeuriger

**Elke trede krijgt een eigen random-stroom** (`SeedSequence.spawn`), afgeleid
van `--seed` en de positie van de trede in de ladder. Daardoor hangt het
resultaat niet af van de volgorde waarin of het aantal processen waarmee
gemeten wordt. Vóór 2026-08-07 deelden alle tredes één rng, en dan
veranderden de cijfers zodra de volgorde veranderde -- zie F15.
"""
import argparse
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from factosim.sim import Config
from factosim.tasks import CURRICULUM, ORE_PATCH, TASKS


def meet_trede(naam, kiem, n_envs=512, episodes=12, seed=0):
    """Vloer van één trede. Losstaand zodat hij in een eigen proces kan.

    `kiem` is een `SeedSequence`, niet een int: die is per trede uniek en
    onafhankelijk van de andere tredes.
    """
    rng = np.random.default_rng(kiem)
    env = TASKS[naam](Config(n_envs=n_envs, height=12, width=12,
                             ore_patch=ORE_PATCH, seed=seed))
    got = []
    for _ in range(episodes):
        env.reset()
        for _ in range(env.build_steps):
            _, _, _, info = env.step(env.random_actions(rng))
        got.append(info["produced"])
    g = np.concatenate(got)
    return {
        "taak": naam,
        "potjes": int(g.size),
        "raak": int((g > 0).sum()),
        "frac": float((g > 0).mean()),
        "gem": float(g.mean()),
        "max": int(g.max()),
        "budget": int(env.build_steps),
    }


def kiemen(taken, seed):
    """Eén onafhankelijke stroom per trede, op naam vastgepind.

    Op positie in de LADDER, niet op positie in `taken` -- anders verandert
    de stroom zodra je een deelverzameling meet.
    """
    alle = np.random.SeedSequence(seed).spawn(len(CURRICULUM))
    per_naam = dict(zip(CURRICULUM, alle))
    return [per_naam[t] for t in taken]


def run(taken, n_envs=512, episodes=12, seed=0, jobs=None):
    ks = kiemen(taken, seed)
    if jobs == 1:
        return [meet_trede(t, k, n_envs, episodes, seed)
                for t, k in zip(taken, ks)]

    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(meet_trede, t, k, n_envs, episodes, seed)
                   for t, k in zip(taken, ks)]
        klaar = [f.result() for f in futures]
    # submit-volgorde is niet af-volgorde; terugzetten op ladder-volgorde
    op_naam = {r["taak"]: r for r in klaar}
    return [op_naam[t] for t in taken]


def main():
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--task", nargs="+", default=None, choices=sorted(TASKS),
                   help="default: de hele ladder")
    p.add_argument("--n-envs", type=int, default=512)
    p.add_argument("--episodes", type=int, default=12)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--jobs", type=int, default=0,
                   help="0 = zoveel als er cores zijn; 1 = serieel")
    a = p.parse_args()

    taken = a.task or [t for t in CURRICULUM if t in TASKS]
    jobs = a.jobs or min(len(taken), (__import__("os").cpu_count() or 1))

    t0 = time.perf_counter()
    rijen = run(taken, a.n_envs, a.episodes, a.seed, jobs)
    duur = time.perf_counter() - t0

    print(f"{'trede':8s} {'budget':>7s} {'kans op score':>14s} "
          f"{'raak/potjes':>16s} {'gem.':>8s} {'max':>6s}")
    for r in rijen:
        print(f"{r['taak']:8s} {r['budget']:7d} {r['frac']:13.3%} "
              f"{r['raak']:7d}/{r['potjes']:<8d} {r['gem']:8.2f} {r['max']:6d}")

    potjes = rijen[0]["potjes"] if rijen else 0
    print(f"\n{len(taken)} tredes x {potjes} potjes in {duur:.1f} s "
          f"({jobs} proces{'sen' if jobs > 1 else ''}, seed {a.seed})")


if __name__ == "__main__":
    main()
