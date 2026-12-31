"""What the tests of learning task 1 share."""

from dataclasses import replace

from game import chains
from game.world import Ore
from tasks.episode import Action
from tasks.faults import Changes, Situation

DONE = Action("done")


def situation(product, parts, changes=Changes(), fault="belt_gap", amount=1000):
    """A chain with its drill on (4, 10), for tests that must know the tiles."""
    chain = tuple(replace(p, x=p.x + 4, y=p.y + 10) for p in parts)
    return Situation(0, fault, product, chain, (Ore(chains.PRODUCTS[product], 3, 9, 4, 4, amount),), changes, (), 3600)


def finish(env, *actions):
    """Does all this, then "done": what "done" itself brought, and the info."""
    for action in actions:
        observation, _, finished, info = env.step(action)
        assert not finished and observation["failed"] is None, (action, observation["failed"])
    _, reward, finished, info = env.step(DONE)
    assert finished
    return reward, info
