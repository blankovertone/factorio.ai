"""Learning task 1 as a practice environment: repair the factory.

    env = Repair(world)
    observation = env.reset(seed)
    observation, reward, finished, info = env.step(Action("remove", 5, 4))
"""

from __future__ import annotations

from dataclasses import dataclass

from game.chains import PRODUCTS
from game.world import NORTH, Result, World
from tasks.faults import SIZE, Situation, generate, stage

MAX_ACTIONS = 20
ACTION_COST = 0.01  # all 20 together cost far less than a success is worth
KINDS = ("place", "remove", "fill", "empty", "done")
BUILDINGS = ("burner-mining-drill", "transport-belt", "underground-belt", "burner-inserter",
             "stone-furnace", "wooden-chest")
FILL = 20  # coal per fill action: a drill burns 4 in the whole test

# The test after "done". First everything gets time to travel: an ore needs up
# to 20 seconds from drill to chest. The minute after that is what counts.
TRAVEL_TICKS = 1800
COUNT_TICKS = 3600
# A burner drill mines 15 a minute and sets the pace of every chain. Counting
# starts in the middle of a cycle, so a working chain can show 14.
ENOUGH = 13


@dataclass(frozen=True)
class Action:
    """`name`, `direction` and `underground` are only for "place"."""
    kind: str
    x: int = 0
    y: int = 0
    name: str | None = None
    direction: int = NORTH
    underground: str | None = None


def entity_at(state: list[dict], x: int, y: int) -> dict | None:
    return next((e for e in state if e["x"] <= x < e["x"] + e["w"] and e["y"] <= y < e["y"] + e["h"]), None)


class Repair:
    def __init__(self, world: World):
        if (world.area["w"], world.area["h"]) != (SIZE, SIZE):
            raise ValueError(f"the task needs an area of {SIZE}x{SIZE}")
        self.w = world
        self.situation: Situation | None = None
        self.finished = True

    def reset(self, seed: int, fault: str | None = None, step: int = 2) -> dict:
        return self.start(generate(seed, fault, step))

    def start(self, situation: Situation) -> dict:
        self.situation = situation
        stage(self.w, situation)
        self.actions, self.changed, self.finished = 0, False, False
        return self._observe()

    def step(self, action: Action) -> tuple[dict, float, bool, dict]:
        if self.finished:
            raise RuntimeError("the episode is finished; call reset()")
        info = {"fault": self.situation.fault}
        reward, failed = 0.0, None
        if action.kind != "done":
            result = self._do(action)
            self.actions += 1
            self.changed |= result.ok
            reward, failed = -ACTION_COST, None if result.ok else result.reason
        if action.kind == "done" or self.actions == MAX_ACTIONS:
            self.finished = True
            info |= self._test() | {"actions": self.actions, "changed": self.changed}
            reward += info["success"]
        return self._observe(failed), reward, self.finished, info

    def _do(self, a: Action) -> Result:
        if a.kind == "place":
            if a.name not in BUILDINGS:
                return Result(False, "not available")
            return self.w.place(a.name, a.x, a.y, a.direction, a.underground)
        if a.kind == "remove":
            return self.w.remove(a.x, a.y)
        if a.kind == "empty":
            return self.w.empty_chest(a.x, a.y)
        if a.kind == "fill":
            # Only what burns coal: coal in a chest would be a delivery by hand.
            target = self.w.at(a.x, a.y)
            if target and "fuel" not in target:
                return Result(False, "does not burn coal")
            return self.w.insert(a.x, a.y, "coal", FILL)
        return Result(False, "unknown action")

    def _observe(self, failed: str | None = None) -> dict:
        """Everything a player could see. The name of the fault is not in here."""
        s = self.situation
        return {
            "assignment": {"product": s.product, "chest": list(s.chest)},
            "ground": self.w.terrain()[0],
            "ores": self.w.ores(),
            "state": self.w.state(),
            "ground_items": self.w.ground_items(),
            "failed": failed,
            "actions_left": MAX_ACTIONS - self.actions,
        }

    def _counts(self) -> dict[str, int]:
        product = self.situation.product
        chest = self.w.at(*self.situation.chest) or {"name": None}
        return {
            "chest": chest["contents"].get(product, 0) if chest["name"] == "wooden-chest" else 0,
            "made": self.w.produced(product),
            "mined": self.w.produced(PRODUCTS[product]),
        }

    def _test(self) -> dict:
        """Does the product keep coming? Three things must all be fresh in the
        counted minute, or an old stock would pass for a repair:
          chest  what arrived in the chest of the assignment
          made   what the furnace made (or the drill, when ore is asked)
          mined  the ore it takes
        The chest must also have gained since "done": moving its old contents out
        and back in brings nothing."""
        start = self._counts()
        self.w.run(TRAVEL_TICKS)
        before = self._counts()
        self.w.run(COUNT_TICKS)
        after = self._counts()
        gained = {k: after[k] - before[k] for k in after}
        works = min(*gained.values(), after["chest"] - start["chest"]) >= ENOUGH
        untouched = self.situation.fault != "no_fault" or not self.changed
        return {"success": works and untouched, "gained": gained}
