"""Plays the faults on a server where somebody watches."""

from __future__ import annotations

import time

from game.server import Server
from game.world import World
from tasks.episode import TRIALS, Action, Repair, Trial
from tasks.faults import DESCRIPTION, RIGHT_AS_IS, SIZE
from tasks.teacher import plan

# To the right of the chains of game.watch, so those stay as they are. Cliffs
# need multiples of 4.
X0, Y0 = 80, -16
# Around the field, with the text: its reset takes the old text away.
FRAME = 4
FRAME_W, FRAME_H = 60, SIZE + 2 * FRAME
TEST_SPEED = 6  # the test takes 90 seconds or more; nobody wants to watch all of that


def next_action(observation: dict) -> tuple[Action, str]:
    """What the script does now, as an action and in words."""
    todo = plan(observation)
    if not todo:
        return Action("done"), "done, now the test"
    need, (action, *_) = todo[0]
    if need is None:
        return action, "clean up what is of no use any more"
    return action, {"place": f"place {action.name}", "remove": "remove what is here", "fill": "fill with coal"}[action.kind]


def show_one(w: World, frame: World, fault: str, seed: int, pause: float,
             product: str | None = None) -> bool:
    frame.reset()
    w.speed = World.speed
    env = Repair(w)
    observation, finished, total = env.reset(seed, fault, product=product), False, 0.0
    product = env.situation.product
    line = iter(range(1, SIZE + FRAME))  # room for every action and the result
    w.label(f"Asked: {product} in the chest. Fault: {DESCRIPTION[fault]}", 0, -2)
    w.say(f"[AI] {DESCRIPTION[fault]}")
    w.resume()
    time.sleep(2 * pause)
    while not finished:
        action, words = next_action(observation)
        w.label(f"script: {words}", SIZE + 1, next(line))
        if action.kind == "done":
            w.speed = TEST_SPEED
        else:
            w.label("x", action.x, action.y)
        observation, reward, finished, info = env.step(action)
        total += reward
        if not finished:
            w.resume()
            time.sleep(pause)
    good = "rightly left alone" if fault in RIGHT_AS_IS else "repaired"
    result = good if info["success"] else "NOT repaired"
    w.label(f"{result}: {info['gained']['chest']} {product} in the last {TRIALS.get(product, Trial()).count // 60} seconds", SIZE + 1, next(line))
    w.label(f"reward {total:.3f}, buildings of no use: {info['waste']}", SIZE + 1, next(line))
    w.say(f"[AI] {result}")
    w.resume()
    time.sleep(2 * pause)
    print(f"{fault:<16} {result}, {info['actions']} actions, {info['gained']['chest']} {product}, "
          f"reward {total:.3f}, waste {info['waste']}", flush=True)
    return info["success"]


def show(name: str, game_port: int, rcon_port: int, faults: list[str], seed: int, pause: float,
         product: str | None = None) -> None:
    # as_is: connecting must not freeze what somebody is looking at.
    rcon = Server(name, game_port, rcon_port).connect()
    w = World(rcon, X0, Y0, SIZE, SIZE, as_is=True)
    frame = World(rcon, X0 - FRAME, Y0 - FRAME, FRAME_W, FRAME_H, as_is=True)
    try:
        w.spectate()
        for i, fault in enumerate(faults):  # another seed each time: other products and shapes
            show_one(w, frame, fault, seed + i, pause, product)
    finally:
        w.resume()  # also after Ctrl+C
