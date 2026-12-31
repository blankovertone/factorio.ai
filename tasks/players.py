"""Who can play learning task 1: a player gets the observation and answers with
an action. `make(name, seed)` gives a new one for every episode."""

from __future__ import annotations

import random
from collections.abc import Callable

from game.world import EAST, NORTH, SOUTH, WEST
from tasks.episode import BUILDINGS, KINDS, Action
from tasks.teacher import script

Player = Callable[[dict], Action]


def idle(observation: dict) -> Action:
    """Changes nothing: shows that a fault is real, and that no fault is none."""
    return Action("done")


def _random_action(rng: random.Random, tiles: list[tuple[int, int]]) -> Action:
    kind = rng.choice(KINDS)
    x, y = rng.choice(tiles)
    if kind != "place":
        return Action(kind, x, y)
    name = rng.choice(BUILDINGS)
    end = rng.choice(["entrance", "exit"]) if name == "underground-belt" else None
    return Action(kind, x, y, name, rng.choice([NORTH, EAST, SOUTH, WEST]), end)


def random_player(rng: random.Random) -> Player:
    """The floor: any action on any tile."""
    def play(observation: dict) -> Action:
        size = range(len(observation["ground"]))
        return _random_action(rng, [(x, y) for y in size for x in size])
    return play


def random_near(rng: random.Random) -> Player:
    """Also random, but only on and right beside what is built."""
    def play(observation: dict) -> Action:
        size = range(len(observation["ground"]))
        near = {(x, y) for e in observation["state"]
                for x in range(e["x"] - 1, e["x"] + e["w"] + 1) for y in range(e["y"] - 1, e["y"] + e["h"] + 1)}
        # Everything may be gone by now.
        return _random_action(rng, sorted(t for t in near if t[0] in size and t[1] in size) or [(0, 0)])
    return play


PLAYERS: dict[str, Callable[[random.Random], Player]] = {
    "idle": lambda rng: idle,
    "script": lambda rng: script,
    "random": random_player,
    "near": random_near,
}


def make(name: str, seed: int) -> Player:
    return PLAYERS[name](random.Random(f"{name} {seed}"))
