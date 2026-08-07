"""Random baseline per task van de basisladder.

Dit is de vloer waar elke policy overheen moet. Zolang je die niet kent,
weet je niet of een trainingsresultaat iets betekent.

Draai:
    python scripts/baselines.py                    # alle tasks, parallel
    python scripts/baselines.py --task B.001 B.002 # een selectie
    python scripts/baselines.py --jobs 1           # serieel, om te vergelijken
    python scripts/baselines.py --episodes 40 --n-envs 1024   # nauwkeuriger
    python scripts/baselines.py --palette both      # vloer met en zonder palette

**De vloer wordt sinds 2026-08-07 binnen het palette van de task getrokken.**
Een random agent die over de volle actieruimte gokt is geen vergelijkingspunt
voor een policy die alleen belts mag plaatsen. `--palette off` geeft de oude
vloer terug, `--palette both` zet ze naast elkaar (F18).

**Elke task krijgt een eigen random-stroom** (`SeedSequence.spawn`), afgeleid
van `--seed` en de positie van de task in de ladder. Daardoor hangt het
resultaat niet af van de volgorde waarin of het aantal processen waarmee
gemeten wordt. Vóór 2026-08-07 deelden alle tasks één rng, en dan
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


def measure_task(naam, kiem, n_envs=512, episodes=12, seed=0, palette=True):
    """Vloer van één task. Losstaand zodat hij in een eigen proces kan.

    `kiem` is een `SeedSequence`, niet een int: die is per task uniek en
    onafhankelijk van de andere tasks.

    `palette=False` zet de beperking van de task uit en meet de vloer over de
    volle actieruimte -- dat is de vloer van vóór 2026-08-07, en het
    vergelijkingspunt waartegen de winst van het palette afgelezen wordt.
    """
    rng = np.random.default_rng(kiem)
    kw = {} if palette else {"palette": None}
    env = TASKS[naam](Config(n_envs=n_envs, height=12, width=12,
                             ore_patch=ORE_PATCH, seed=seed), **kw)
    got = []
    for _ in range(episodes):
        env.reset()
        for _ in range(env.build_steps):
            _, _, _, info = env.step(env.random_actions(rng))
        got.append(info["produced"])
    g = np.concatenate(got)
    return {
        "task": naam,
        "potjes": int(g.size),
        "raak": int((g > 0).sum()),
        "frac": float((g > 0).mean()),
        "gem": float(g.mean()),
        "max": int(g.max()),
        "budget": int(env.build_steps),
        "acties": int(len(env.build_actions())),
    }


def seed_streams(taken, seed):
    """Eén onafhankelijke stroom per task, op naam vastgepind.

    Vastgepind op `sorted(TASKS)` -- **alle** tasks die bestaan, niet op de
    ladder en niet op `taken`. Twee redenen, allebei een keer misgegaan:

    - op positie in `taken` verandert de stroom zodra je een deelverzameling
      meet, en dan hangt het cijfer af van hoe je het commando aanroept
    - op positie in `CURRICULUM` verandert hij zodra er een task uit de
      ladder gaat. Toen B.004/B.006/B.010 eruit gingen (DEC-19) zou elke
      floor van F18 stilletjes een andere stroom hebben gekregen

    `sorted(TASKS)` verandert alleen als er een task bijkomt met een naam die
    ertussen sorteert -- en dan is het ook echt een andere ladder.
    """
    namen = sorted(TASKS)
    alle = np.random.SeedSequence(seed).spawn(len(namen))
    per_naam = dict(zip(namen, alle))
    return [per_naam[t] for t in taken]


def run(taken, n_envs=512, episodes=12, seed=0, jobs=None, palette=True):
    ks = seed_streams(taken, seed)
    if jobs == 1:
        return [measure_task(t, k, n_envs, episodes, seed, palette)
                for t, k in zip(taken, ks)]

    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(measure_task, t, k, n_envs, episodes, seed, palette)
                   for t, k in zip(taken, ks)]
        klaar = [f.result() for f in futures]
    # submit-volgorde is niet af-volgorde; terugzetten op ladder-volgorde
    op_naam = {r["task"]: r for r in klaar}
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
    p.add_argument("--palette", choices=("on", "off", "both"), default="on",
                   help="'uit' meet over de volle actieruimte; "
                        "'beide' zet de twee vloeren naast elkaar")
    a = p.parse_args()

    taken = a.task or [t for t in CURRICULUM if t in TASKS]
    jobs = a.jobs or min(len(taken), (__import__("os").cpu_count() or 1))

    t0 = time.perf_counter()
    rijen = run(taken, a.n_envs, a.episodes, a.seed, jobs, a.palette != "off")
    zonder = (run(taken, a.n_envs, a.episodes, a.seed, jobs, False)
              if a.palette == "both" else None)
    duur = time.perf_counter() - t0

    if zonder is None:
        print(f"{'task':8s} {'budget':>7s} {'acties':>7s} {'kans op score':>14s} "
              f"{'raak/potjes':>16s} {'gem.':>8s} {'max':>6s}")
        for r in rijen:
            print(f"{r['task']:8s} {r['budget']:7d} {r['acties']:7d} "
                  f"{r['frac']:13.3%} {r['raak']:7d}/{r['potjes']:<8d} "
                  f"{r['gem']:8.2f} {r['max']:6d}")
    else:
        # Dezelfde kiem per task in beide kolommen, dus het verschil komt van
        # het palette en niet van een andere trekking.
        print(f"{'task':8s} {'budget':>7s} {'acties':>13s} "
              f"{'vloer zonder':>13s} {'vloer met':>13s} {'factor':>8s}")
        for r, z in zip(rijen, zonder):
            factor = (r["frac"] / z["frac"]) if z["frac"] else float("nan")
            print(f"{r['task']:8s} {r['budget']:7d} "
                  f"{z['acties']:6d}->{r['acties']:<6d} "
                  f"{z['frac']:12.3%} {r['frac']:12.3%} "
                  f"{'-' if factor != factor else f'{factor:7.1f}x':>8s}")

    potjes = rijen[0]["potjes"] if rijen else 0
    print(f"\n{len(taken)} tasks x {potjes} potjes in {duur:.1f} s "
          f"({jobs} proces{'sen' if jobs > 1 else ''}, seed {a.seed}, "
          f"palette {a.palette})")


if __name__ == "__main__":
    main()
