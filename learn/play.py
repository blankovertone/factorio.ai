"""Plays many episodes at once: one server and one process per lane.

Processes and not threads: the script and the encoding are Python, and threads
would wait for each other there.
"""

from __future__ import annotations

import multiprocessing as mp
import random
import time
import traceback
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from multiprocessing.synchronize import Lock
from pathlib import Path
from queue import Empty

from game.benchmark import MIN_FREE_MB, free_mb
from game.rcon import RconError
from game.server import Server, ServerError
from game.world import World
from learn.actions import same_effect
from learn.recipes import RepairWithRecipes
from tasks.episode import Action, Repair
from tasks.players import PLAYERS, Player, make
from tasks.teacher import script

# Memory is the limit, not the processor: a lane with its server takes about 1.5 GB of what
# Windows can give. When that was still 2.5 GB, 12 lanes took all of the pc and a training
# was stopped. 8 fit when nothing else runs; next to other work --servers 4 leaves 10 GB.
MAX_SERVERS = 8
FIRST_CORE = 8  # of 20; the lower ones are for the lanes themselves, the pc and the server Koen watches
NOISE = "noise"  # the script, with random actions in between
CLEAN = 0.4  # part of the noise episodes where the script plays undisturbed
NOISY_STEP = 0.35  # chance of a random action, in the others


def is_model(player: str) -> bool:
    return player.endswith(".pt")


@dataclass(frozen=True)
class Job:
    player: str  # a name from tasks.players, "noise", or the path of a model
    seed: int
    step: int  # as in tasks.faults: 1 to 5 are of L1, 6 to 9 of L2
    fault: str | None = None
    test: bool = True  # False: only collect, skip the minutes after "done"
    keep: bool = False  # give the observations back too
    product: str | None = None  # None: the seed picks one of those that are trained on
    disturb: int = 0  # random actions before the player gets its turn, the same for every player


@dataclass
class Played:
    job: Job
    fault: str
    success: bool | None = None
    reward: float = 0.0
    actions: int = 0
    useless: int | None = None  # buildings that took no part, at the end
    # Per decision: what was done, by the player or as a disturbance, what the
    # script wanted, did that agree, and why the action failed.
    trace: list[dict] = field(default_factory=list)
    observations: list[dict] = field(default_factory=list)
    product: str | None = None  # what was asked, also when the seed picked it


def _disturbance(near: Player, observation: dict) -> Action:
    while (action := near(observation)).kind == "done":  # that would end it
        pass
    return action


def _noise_player(seed: int) -> Player:
    rng = random.Random(f"noise {seed}")
    near = make("near", seed)
    clean = rng.random() < CLEAN

    def play(observation: dict) -> Action:
        if clean or rng.random() >= NOISY_STEP:
            return script(observation)
        return _disturbance(near, observation)
    return play


class Players:
    def __init__(self):
        self.models: dict[str, Player] = {}

    def get(self, job: Job) -> Player:
        if job.player == NOISE:
            return _noise_player(job.seed)
        if job.player in PLAYERS:
            return make(job.player, job.seed)
        if job.player not in self.models:
            import torch  # slow to import, and most jobs need no network

            from learn.network import NetworkPlayer, load
            # Not on the graphics card: that takes 1 GB more in every lane. An answer
            # takes 24 ms instead of 2, little next to the game.
            torch.set_num_threads(1)
            self.models[job.player] = NetworkPlayer(load(Path(job.player), "cpu"))
        return self.models[job.player]


def play(env: Repair, player: Player, job: Job) -> Played:
    observation = env.reset(job.seed, job.fault, job.step, job.product)
    played = Played(job, env.situation.fault, product=env.situation.product)
    finished, near = False, make("near", job.seed)
    while not finished:
        disturbed = len(played.trace) < job.disturb
        action = _disturbance(near, observation) if disturbed else player(observation)
        wanted = script(observation)
        played.trace.append({"disturbed": disturbed, "did": asdict(action), "script": asdict(wanted),
                             "same": same_effect(observation, action, wanted), "failed": None})
        if job.keep:
            played.observations.append(observation)
        # The last action would start the test too.
        if not job.test and (action.kind == "done" or observation["actions_left"] == 1):
            break
        observation, reward, finished, info = env.step(action)
        played.trace[-1]["failed"] = observation["failed"]
        played.reward += reward
        if finished:
            played.success, played.useless = bool(info["success"]), len(info["useless"])
    played.actions = env.actions
    return played


def _connect(server: Server, turn: Lock, tries: int = 3) -> World:
    """One lane at a time, and again when it fails: Ubuntu once answered eight
    questions at the same moment with "catastrophic failure"."""
    for left in reversed(range(tries)):
        try:
            with turn:
                return World(server.connect())
        except (ServerError, RconError):
            if not left:
                raise
            time.sleep(2)


def _lane(server: Server, jobs: mp.Queue, results: mp.Queue, turn: Lock) -> None:
    try:
        world = _connect(server, turn)
        world.speed = 10_000
        env, players = RepairWithRecipes(world), Players()
        while (job := jobs.get()) is not None:
            results.put(play(env, players.get(job), job))
    except Exception:  # a process would die in silence
        results.put(traceback.format_exc())


class Lanes:
    def __init__(self, servers: list[Server]):
        context = mp.get_context("spawn")
        self.jobs, self.results, turn = context.Queue(), context.Queue(), context.Lock()
        self.processes = [context.Process(target=_lane, args=(s, self.jobs, self.results, turn), daemon=True)
                          for s in servers]
        for p in self.processes:
            p.start()

    def play(self, jobs: Iterable[Job], log: Callable[[str], None] = print, every: float = 30) -> Iterator[Played]:
        jobs = list(jobs)
        for job in jobs:
            self.jobs.put(job)
        start = said = time.monotonic()
        for n in range(1, len(jobs) + 1):
            yield self._next()
            now = time.monotonic()
            if now - said > every or n == len(jobs):
                said = now
                log(f"  {n}/{len(jobs)} episodes, {n / (now - start):.1f} per second")

    def _next(self) -> Played:
        while True:
            try:
                result = self.results.get(timeout=10)
            except Empty:
                if not all(p.is_alive() for p in self.processes):
                    raise RuntimeError("a playing process stopped") from None
                continue
            if isinstance(result, str):
                raise RuntimeError(f"a playing process failed:\n{result}")
            return result

    def close(self) -> None:
        # After an error there are jobs nobody will take. Python would wait for
        # them forever when it ends.
        self.jobs.cancel_join_thread()
        for _ in self.processes:
            self.jobs.put(None)
        for p in self.processes:
            p.join(timeout=5)
            if p.is_alive():  # still busy after an error elsewhere
                p.terminate()


@contextmanager
def lanes(n: int, name: str = "net", game_port: int = 34700, rcon_port: int = 27600) -> Iterator[Lanes]:
    """Servers net-1 to net-n, each on a processor core of its own."""
    if not 1 <= n <= MAX_SERVERS:
        raise ValueError(f"1 to {MAX_SERVERS} servers")
    servers = [Server(f"{name}-{i}", game_port + i, rcon_port + i, core=FIRST_CORE + i) for i in range(n)]
    started: list[Server] = []
    playing = None
    try:
        for server in servers:
            if free_mb() < MIN_FREE_MB + 500:
                raise RuntimeError(f"too little memory for {n} servers")
            started.append(server)
            server.start().close()
        playing = Lanes(servers)
        yield playing
    finally:
        if playing:
            playing.close()
        for server in started:
            server.stop()
