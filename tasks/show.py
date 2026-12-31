"""Plays the faults on a server where somebody watches."""

from __future__ import annotations

import time

from game.server import Server
from game.world import World
from tasks.episode import Action, Repair
from tasks.faults import DESCRIPTION, SIZE
from tasks.teacher import script

# To the right of the chains of game.watch, so those stay as they are. Cliffs
# need multiples of 4.
X0, Y0 = 80, -16
# Around the field, with the text: its reset takes the old text away.
FRAME = 4
FRAME_W, FRAME_H = 60, SIZE + 2 * FRAME
TEST_SPEED = 6  # the test takes 90 seconds; nobody wants to watch all of that


def describe(a: Action) -> str:
    return {"place": f"place {a.name}", "remove": "remove what is here", "fill": "fill with coal",
            "empty": "empty the chest"}.get(a.kind, a.kind)


def show_one(w: World, frame: World, fault: str, seed: int, pause: float) -> bool:
    frame.reset()
    w.speed = World.speed
    env = Repair(w)
    observation, finished = env.reset(seed, fault), False
    product = env.situation.product
    line = iter(range(1, SIZE))
    w.label(f"Asked: {product} in the chest. Fault: {DESCRIPTION[fault]}", 0, -2)
    w.say(f"[AI] {DESCRIPTION[fault]}")
    w.resume()
    time.sleep(2 * pause)
    while not finished:
        action = script(observation)
        if action.kind == "done":
            w.label("script: done, now the test", SIZE + 1, next(line))
            w.speed = TEST_SPEED
        else:
            w.label(f"script: {describe(action)}", SIZE + 1, next(line))
            w.label("x", action.x, action.y)
        observation, _, finished, info = env.step(action)
        if not finished:
            w.resume()
            time.sleep(pause)
    good = "rightly left alone" if fault == "no_fault" else "repaired"
    result = good if info["success"] else "NOT repaired"
    w.label(f"{result}: {info['gained']['chest']} {product} in the last minute", SIZE + 1, next(line))
    w.say(f"[AI] {result}")
    w.resume()
    time.sleep(2 * pause)
    print(f"{fault:<16} {result}, {info['actions']} actions, {info['gained']['chest']} {product}", flush=True)
    return info["success"]


def show(name: str, game_port: int, rcon_port: int, faults: list[str], seed: int, pause: float) -> None:
    # as_is: connecting must not freeze what somebody is looking at.
    rcon = Server(name, game_port, rcon_port).connect()
    w = World(rcon, X0, Y0, SIZE, SIZE, as_is=True)
    frame = World(rcon, X0 - FRAME, Y0 - FRAME, FRAME_W, FRAME_H, as_is=True)
    try:
        w.spectate()
        for i, fault in enumerate(faults):  # another seed each time: other products and shapes
            show_one(w, frame, fault, seed + i, pause)
    finally:
        w.resume()  # also after Ctrl+C
