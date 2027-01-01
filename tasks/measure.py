"""Every player on every fault, over many seeds, on several servers at once."""

from __future__ import annotations

import threading
import time
from collections import defaultdict
from contextlib import contextmanager
from collections.abc import Iterator
from dataclasses import dataclass
from queue import Empty, SimpleQueue

from game.benchmark import MIN_FREE_MB, free_mb
from game.chains import ORES
from game.server import Server
from game.world import World
from tasks.episode import Repair
from tasks.faults import ASSEMBLERS, FROM_NOTHING, NAMES, faults_in
from tasks.players import is_network, make

L2_FAULTS = [name for faults in FROM_NOTHING.values() for name in faults]


@dataclass(frozen=True)
class Outcome:
    player: str
    fault: str
    seed: int
    success: bool
    reward: float
    actions: int
    waste: int  # buildings that cost points at the end; without a success that is all of them
    gained: dict[str, int]
    product: str = ""
    decisions: int = 0
    thinking: float = 0.0  # seconds of processor time for all answers together
    slowest: float = 0.0  # seconds, the answer that took longest


def environment(w: World, players: list[str]) -> Repair:
    """A network also sees the recipes."""
    if any(map(is_network, players)):
        from learn.recipes import RepairWithRecipes  # it builds on this package
        return RepairWithRecipes(w)
    return Repair(w)


def play(env: Repair, player: str, fault: str, seed: int, product: str | None = None, step: int = 2) -> Outcome:
    choose = make(player, seed)
    observation, finished, total, times = env.reset(seed, fault, step, product), False, 0.0, []
    while not finished:
        # Of this thread only: the others, and other programs, do not count. Windows
        # counts in steps of 16 ms, so only an average over many says something.
        start = time.thread_time()
        action = choose(observation)
        times.append(time.thread_time() - start)
        observation, reward, finished, info = env.step(action)
        total += reward
    return Outcome(player, fault, seed, info["success"], total, info["actions"], info["waste"], info["gained"],
                   env.situation.product, len(times), sum(times), max(times))


@contextmanager
def worlds(n: int, name: str = "env", game_port: int = 34500, rcon_port: int = 27400, core: int = 0) -> Iterator[list[World]]:
    """Training servers env-1 to env-n, each on a processor core of its own."""
    servers = [Server(f"{name}-{i}", game_port + i, rcon_port + i, core=core + i) for i in range(1, n + 1)]
    try:
        ready = []
        for server in servers:
            if free_mb() < MIN_FREE_MB + 500:
                raise RuntimeError(f"too little memory for {n} servers")
            w = World(server.start())
            w.speed = 10_000
            ready.append(w)
        yield ready
    finally:
        for server in servers:
            server.stop()


def play_all(ready: list[World], jobs: list[tuple[str, str, int, str | None, int]]) -> list[Outcome]:
    todo: SimpleQueue = SimpleQueue()
    for job in jobs:
        todo.put(job)
    players = list({job[0] for job in jobs})
    outcomes: list[Outcome] = []
    errors: list[str] = []

    def work(w: World) -> None:
        env = environment(w, players)
        while not errors:
            try:
                job = todo.get_nowait()
            except Empty:
                return
            try:
                outcomes.append(play(env, *job))
            except Exception as e:  # a thread would die in silence
                errors.append(f"{job}: {e!r}")

    threads = [threading.Thread(target=work, args=(w,)) for w in ready]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if errors:
        raise RuntimeError("; ".join(errors))
    return outcomes


def _cell(outcomes: list[Outcome]) -> str:
    """Success, and per episode: reward, actions (and the most), waste."""
    n = len(outcomes)
    reward, actions, waste = (sum(getattr(o, k) for o in outcomes) / n for k in ("reward", "actions", "waste"))
    return (f"{sum(o.success for o in outcomes):>4}/{n:<4}{reward:>8.3f}"
            f"{f'{actions:.1f} ({max(o.actions for o in outcomes)})':>10}{waste:>8.2f}")


def report(outcomes: list[Outcome], players: list[str]) -> None:
    groups = defaultdict(list)
    for o in outcomes:
        groups[o.fault, o.player].append(o)
        groups["all", o.player].append(o)
        if o.fault in L2_FAULTS:
            groups[o.product, o.player].append(o)
    faults = [n for n in (*NAMES, *ASSEMBLERS, *faults_in(4), *L2_FAULTS, *ORES) if (n, players[0]) in groups]
    wide = max(map(len, [*faults, " " * 16]))
    print(f"{'':<{wide}}" + "".join(f" | {'network' if is_network(p) else p:^35}" for p in players))
    print(f"{'fault':<{wide}}" + f" | {'success':>9}{'reward':>8}{'actions':>10}{'waste':>8}" * len(players))
    for fault in [*faults, "all"]:
        print(f"{fault:<{wide}}" + "".join(" | " + _cell(groups[fault, p]) for p in players))
    for p in players:
        mine = groups["all", p]
        if not any(o.decisions for o in mine):
            continue
        print(f"{'network' if is_network(p) else p}: {1000 * sum(o.thinking for o in mine) / sum(o.decisions for o in mine):.0f} ms "
              f"of processor time per answer, the slowest {1000 * max(o.slowest for o in mine):.0f} ms")
    for o in sorted((o for o in outcomes if o.player == "script" and not o.success), key=lambda o: (o.fault, o.seed)):
        print(f"script failed: {o.fault}, seed {o.seed}, {o.actions} actions, {o.gained}")


def measure(seeds: int, servers: int, first: int, players: list[str], faults: list[str],
            product: str | None = None, step: int = 2, **where) -> list[Outcome]:
    """`where` are the names and ports of the servers, see worlds()."""
    jobs = [(p, f, s, product, step) for s in range(first, first + seeds) for f in faults for p in players]
    with worlds(servers, **where) as ready:
        start = time.perf_counter()
        outcomes = play_all(ready, jobs)
        elapsed = time.perf_counter() - start
    report(outcomes, players)
    print(f"{len(outcomes)} episodes in {elapsed:.0f} s: {len(outcomes) / elapsed:.1f} per second on {servers} servers")
    return outcomes
