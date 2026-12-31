"""Measure speed on separate servers: python -m game.benchmark <what>

  basics    duration of the basic commands with one chain (F59)
  polling   what asking "are you done yet?" costs the server
  size      ticks per second as the factory grows
  observe   what reading the state every so many ticks costs
  parallel  episodes per second with several servers side by side

--pin gives every server one processor core of its own; --speed sets game.speed.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import partial

from game import chains
from game.rcon import Rcon
from game.server import Server
from game.world import Ore, World

IRON = [Ore("iron-ore", 2, 3, 6, 4)]
# One chain is 6x2; a free tile around it keeps the chains independent.
CELL_W, CELL_H = 8, 3
MAX_CHAINS = 200
COLUMNS = 16
WARM_UP = 3600  # after a minute everything in the chain is moving
# The drills run out of coal around tick 72000. Measuring beyond that would
# time a factory that stands still, so every repetition builds a new one.
COAL_LASTS = 60_000
MIN_FREE_MB = 4096


@dataclass
class Options:
    pin: bool = False
    speed: float = 1000  # at most 60 x this many ticks per second


options = Options()

Run = Callable[[World, int], object]


# --- letting time pass -------------------------------------------------------

def tight_run(w: World, ticks: int) -> None:
    """World.run as it is: asks again as soon as the answer is in."""
    w.run(ticks, options.speed)


def paced_wait(left: int, speed: float) -> float:
    """Seconds until the server can be done at the very earliest. Speed 1 is 60
    ticks per second, so waiting this long never overshoots."""
    return max(0.001, left / (60 * speed))


def paced_run(w: World, ticks: int) -> int:
    """Proposal for World.run: sleep while the server cannot be done anyway.
    Returns the number of polls."""
    return _run_until_done(w, ticks, lambda left: paced_wait(left, options.speed))


def fixed_run(w: World, ticks: int, gap: float) -> int:
    return _run_until_done(w, ticks, lambda left: gap)


def _run_until_done(w: World, ticks: int, wait: Callable[[int], float]) -> int:
    w._lua("run_ticks", ticks=ticks, speed=options.speed)
    left, polls = ticks, 0
    while left > 0:
        pause = wait(left)
        if pause:
            time.sleep(pause)
        left = w._lua("ticks_left")["left"]
        polls += 1
    return polls


def unpolled_rate(w: World, seconds: float) -> float:
    """Ticks per second while nobody asks the server anything."""
    before = w.tick()
    start = time.perf_counter()
    w._lua("run_ticks", ticks=10_000_000, speed=options.speed)
    time.sleep(seconds)
    ticks = w.tick() - before
    elapsed = time.perf_counter() - start
    w._lua("run_ticks", ticks=0, speed=1000)
    return ticks / elapsed


# --- the factory -------------------------------------------------------------

def spots(n: int) -> list[tuple[int, int]]:
    """Top-left tile of the drill of each of `n` chains."""
    return [(1 + CELL_W * (i % COLUMNS), 1 + CELL_H * (i // COLUMNS)) for i in range(n)]


def big_world(rcon: Rcon) -> World:
    """Room for MAX_CHAINS. The same area for every size, so that only the
    number of machines differs between measurements."""
    return World(rcon, width=CELL_W * COLUMNS, height=CELL_H * math.ceil(MAX_CHAINS / COLUMNS) + 1)


def build(w: World, n: int) -> None:
    w.reset([Ore("iron-ore", x, y, 2, 2) for x, y in spots(n)])
    for x, y in spots(n):
        chains.drill_furnace_chest(w, x, y)
    w.run(WARM_UP)


def require_working(w: World, n: int) -> None:
    """A factory that stopped is cheap to simulate and would flatter the result."""
    working = sum(e["name"] == "burner-mining-drill" and e.get("status") == "working" for e in w.state())
    if working != n:
        raise RuntimeError(f"only {working} of {n} drills are working")


# --- measurements ------------------------------------------------------------

def timed(work: Callable[[], object]) -> float:
    start = time.perf_counter()
    work()
    return time.perf_counter() - start


def spread(values: list[float], digits: int = 0) -> str:
    return f"{statistics.median(values):.{digits}f} ({min(values):.{digits}f}-{max(values):.{digits}f})"


def start(number: int) -> tuple[Server, Rcon]:
    server = Server(f"scale-{number}", 34309 + number, 27209 + number)
    try:
        rcon = server.start()
        if options.pin:
            # Factorio's threads wait for each other every tick; on one core that
            # costs far less than waking up another core. A thread may end while
            # taskset walks the list, so its exit code says nothing.
            pid = f"$(cat ~/factorio-ai/{server.name}/pid)"
            _ubuntu(f"taskset -acp {number} {pid} > /dev/null 2>&1 || true")
            if _ubuntu(f"taskset -cp {pid}").split()[-1] != str(number):
                raise RuntimeError(f"{server.name} is not pinned to core {number}")
    except BaseException:
        server.stop()
        raise
    return server, rcon


@contextmanager
def one_server() -> Iterator[Rcon]:
    server, rcon = start(1)
    try:
        yield rcon
        rcon.close()
    finally:
        server.stop()


def basics() -> None:
    def measure(name: str, times: int, work: Callable[[], object]) -> None:
        print(f"{name:<42} {timed(lambda: [work() for _ in range(times)]) / times * 1000:8.1f} ms")

    with one_server() as rcon:
        w = World(rcon)

        def episode(ticks: int) -> None:
            w.reset(IRON)
            chains.drill_furnace_chest(w, 4, 4)
            w.run(ticks)

        episode(1)
        measure("read state", 200, w.state)
        measure("reset area", 50, lambda: w.reset(IRON))
        measure("reset + build chain, 1 tick", 50, lambda: episode(1))
        measure("reset + build chain, 3600 ticks (1 min)", 20, lambda: episode(3600))
        episode(1)
        measure("36000 ticks only (10 min)", 1, lambda: w.run(36000))


def polling(repeats: int) -> None:
    """One chain, 36000 ticks. Only the way of waiting differs."""
    ticks = 36_000
    ways: dict[str, Callable[[World, int], int]] = {
        "no pause (as World.run)": partial(fixed_run, gap=0),
        "pause 1 ms": partial(fixed_run, gap=0.001),
        "pause 5 ms": partial(fixed_run, gap=0.005),
        "pause 20 ms": partial(fixed_run, gap=0.020),
        "paced (proposal)": paced_run,
    }
    with one_server() as rcon:
        w = big_world(rcon)
        rates: dict[str, list[float]] = {name: [] for name in [*ways, "no polling at all"]}
        polls: dict[str, int] = {}
        for _ in range(repeats):
            for name, way in ways.items():
                build(w, 1)
                start = time.perf_counter()
                polls[name] = way(w, ticks)
                rates[name].append(ticks / (time.perf_counter() - start))
                require_working(w, 1)
            build(w, 1)
            rates["no polling at all"].append(unpolled_rate(w, 0.4))  # short: the coal must last
            require_working(w, 1)
    print(f"{'way of waiting':<26}{'polls':>7}  ticks/s: median (min-max)")
    for name, values in rates.items():
        print(f"{name:<26}{polls.get(name, 0):>7}  {spread(values)}")


def size(repeats: int, sizes: list[int]) -> None:
    ticks = 18_000
    rates: dict[tuple[int, str], list[float]] = {}
    ways: dict[str, Run] = {"paced": paced_run, "World.run": tight_run}
    with one_server() as rcon:
        w = big_world(rcon)
        for _ in range(repeats):
            for n in sizes:
                for name, way in ways.items():
                    build(w, n)
                    elapsed = timed(lambda: way(w, ticks))
                    rates.setdefault((n, name), []).append(ticks / elapsed)
                    require_working(w, n)
    print(f"{'chains':>6}{'machines':>10}  {'paced: ticks/s':<26}{'us/tick':>8}  {'World.run: ticks/s':<26}")
    for n in sizes:
        paced = rates[n, "paced"]
        print(f"{n:>6}{4 * n:>10}  {spread(paced):<26}{1e6 / statistics.median(paced):>8.0f}  "
              f"{spread(rates[n, 'World.run']):<26}")


def observe(repeats: int, sizes: list[int]) -> None:
    ticks = 18_000
    intervals = [ticks, 3600, 300, 60]
    ways: dict[str, Run] = {"paced": paced_run, "World.run": tight_run}
    assert WARM_UP + ticks < COAL_LASTS
    with one_server() as rcon:
        w = big_world(rcon)
        for n in sizes:
            build(w, n)
            reads = [timed(w.state) * 1000 for _ in range(50)]
            reply = len(json.dumps(w.state()))
            print(f"\n{n} chains: one state() takes {spread(reads, 2)} ms, about {reply / 1024:.1f} kB")
            rates: dict[tuple[int, str], list[float]] = {}
            for _ in range(repeats):
                for interval in intervals:
                    for name, way in ways.items():
                        build(w, n)

                        def play() -> None:
                            for _ in range(ticks // interval):
                                way(w, interval)
                                if interval < ticks:
                                    w.state()

                        elapsed = timed(play)
                        rates.setdefault((interval, name), []).append(ticks / elapsed)
                        require_working(w, n)
            print(f"{'state() every':<16}{'paced: ticks/s':<26}{'World.run: ticks/s':<26}")
            for interval in intervals:
                label = f"{interval} ticks" if interval < ticks else "never"
                print(f"{label:<16}{spread(rates[interval, 'paced']):<26}{spread(rates[interval, 'World.run']):<26}")


def _ubuntu(command: str) -> str:
    return subprocess.run(["wsl.exe", "--exec", "bash", "-c", command],
                          capture_output=True, text=True, check=True, timeout=30).stdout


def free_mb() -> int:
    return int(_ubuntu("awk '/MemAvailable/ {print int($2 / 1024)}' /proc/meminfo"))


def memory_mb(servers: list[Server]) -> list[int]:
    """Resident memory per server."""
    names = " ".join(s.name for s in servers)
    out = _ubuntu(f'for n in {names}; do ps -o rss= -p "$(cat ~/factorio-ai/$n/pid)"; done')
    return [int(line) // 1024 for line in out.split()]


def episodes_per_second(worlds: list[World], run: Run, seconds: float) -> float:
    """Every world plays episodes in its own thread until the time is up. Only
    counts when every tick was really played and every episode made plates."""
    ticks = 3600
    ready = threading.Barrier(len(worlds))
    speeds = [0.0] * len(worlds)

    def play(i: int) -> None:
        w = worlds[i]
        w._lua("run_ticks", ticks=0, speed=1000)  # freeze, or it ticks on until the first reset
        first_tick = w.tick()
        ready.wait()
        start, n = time.perf_counter(), 0
        while time.perf_counter() - start < seconds:
            w.reset(IRON)
            chest = chains.drill_furnace_chest(w, 4, 4)
            run(w, ticks)
            n += 1
        elapsed = time.perf_counter() - start
        played = w.tick() - first_tick
        plates = w.at(*chest)["contents"].get("iron-plate", 0)
        if played == n * ticks and plates > 0:
            speeds[i] = n / elapsed
        else:
            print(f"server {i + 1}: {n} episodes, {played} ticks, {plates} plates in the last one")

    threads = [threading.Thread(target=play, args=(i,)) for i in range(len(worlds))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if not all(speeds):
        raise RuntimeError("a server failed or skipped ticks during the measurement")
    return sum(speeds)


def parallel(repeats: int, counts: list[int], seconds: float = 3) -> None:
    servers: list[Server] = []
    worlds: list[World] = []
    before = free_mb()
    print(f"free memory before: {before} MB")
    print(f"{'servers':>7}  {'paced: episodes/s':<22}{'World.run: episodes/s':<24}{'MB per server':<16}{'free MB':>8}")
    try:
        for count in counts:
            while len(servers) < count:
                used = (before - free_mb()) / len(servers) if servers else 500
                if free_mb() - used < MIN_FREE_MB:
                    print(f"stopped at {len(servers)} servers: too little memory left")
                    return
                server, rcon = start(len(servers) + 1)
                servers.append(server)
                worlds.append(World(rcon))
            results = {run: [episodes_per_second(worlds, run, seconds) for _ in range(repeats)]
                       for run in (paced_run, tight_run)}
            rss = memory_mb(servers)
            print(f"{count:>7}  {spread(results[paced_run], 1):<22}{spread(results[tight_run], 1):<24}"
                  f"{f'{min(rss)}-{max(rss)}':<16}{free_mb():>8}", flush=True)
    finally:
        for server in servers:
            server.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["basics", "polling", "size", "observe", "parallel"])
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--sizes", type=int, nargs="+", help=f"numbers of chains, at most {MAX_CHAINS}")
    parser.add_argument("--servers", type=int, nargs="+", default=[1, 2, 4, 8, 12])
    parser.add_argument("--pin", action="store_true", help="one processor core per server")
    parser.add_argument("--speed", type=float, default=1000)
    args = parser.parse_args()
    options.pin, options.speed = args.pin, args.speed
    if args.what == "basics":
        basics()
    elif args.what == "polling":
        polling(args.repeats)
    elif args.what == "size":
        size(args.repeats, args.sizes or [0, 1, 10, 50, 200])
    elif args.what == "observe":
        observe(args.repeats, args.sizes or [1, 200])
    else:
        parallel(args.repeats, sorted(args.servers))


if __name__ == "__main__":
    main()
