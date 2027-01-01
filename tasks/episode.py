"""Learning task 1 as a practice environment: repair the factory.

    env = Repair(world)
    observation = env.reset(seed)
    observation, reward, finished, info = env.step(Action("remove", 5, 4))
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple

from game.chains import ORES
from game.world import NORTH, Result, World
from tasks.faults import MAX_ACTIONS, RIGHT_AS_IS, SIZE, Situation, generate, stage
from tasks.flow import Flow, Look, is_full

# The reward: 1 for a success, minus these and the price of how the line looks
# (line.py). Whatever a player does, a success is worth more than no success: 30
# times the dearest useless building (a drill) costs 0.93. See
# test_any_success_beats_any_failure.
ACTION_COST = 0.002
# Per ore, stone or wood in what the player adds to the factory. Taking that away
# again, or replacing it, gives it back. What stood there at the start costs
# nothing to turn or put back, and brings nothing in: tearing down never pays.
MATERIAL_COST = 0.001
# For each building that took no part in the delivery. More than removing it.
WASTE_COST = 0.015
KINDS = ("place", "remove", "fill", "done")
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


class Trial(NamedTuple):
    """How long the test takes, and how much of each thing must be fresh."""
    travel: int = TRAVEL_TICKS
    count: int = COUNT_TICKS
    enough: int = ENOUGH  # of the product: made, and arrived in the chest
    mined: int = ENOUGH


# One steel takes 5 plates and 16 seconds, so a chain makes 3 a minute and the
# first takes 40 to 50 seconds. What was under way when the drill stopped gives
# no more than 1 after this travel time (F73).
# A brick takes two stone: 7 or 8 in the usual minute.
TRIALS = {"steel-plate": Trial(travel=3600, count=7200, enough=5, mined=25), "stone-brick": Trial(enough=6)}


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
        self.w = self._grass = world
        self._land = world.on_land()
        raw = world.raw_material(BUILDINGS)
        self.prices = {name: MATERIAL_COST * raw[name] for name in BUILDINGS}
        self.situation: Situation | None = None
        self.finished = True

    def reset(self, seed: int, fault: str | None = None, step: int = 2, product: str | None = None) -> dict:
        return self.start(generate(seed, fault, step, product))

    def start(self, situation: Situation) -> dict:
        self.situation = situation
        field = self._land if situation.cut else self._grass
        if field is not self.w:
            # What still works on the other one would count as made.
            self.w.clear()
            self.w = field
        stage(self.w, situation)
        self.actions, self.changed, self.finished = 0, False, False
        self.spent = 0.0  # on material, minus what came back
        self.at_start = {(e["name"], e["x"], e["y"]) for e in self.w.state()}
        return self._observe()

    def step(self, action: Action) -> tuple[dict, float, bool, dict]:
        if self.finished:
            raise RuntimeError("the episode is finished; call reset()")
        info = {"fault": self.situation.fault}
        reward, failed = 0.0, None
        if action.kind != "done":
            price = self._price(action)
            result = self._do(action)
            self.actions += 1
            self.changed |= result.ok
            reward, failed = -ACTION_COST, None if result.ok else result.reason
            if result.ok:
                self.spent += price
                reward -= price
        if action.kind == "done" or self.actions == MAX_ACTIONS:
            self.finished = True
            info |= self._test() | {"actions": self.actions, "changed": self.changed, "material": self.spent}
            reward += info["success"] - WASTE_COST * info["waste"] - info["line"]
        return self._observe(failed, action), reward, self.finished, info

    def _price(self, a: Action) -> float:
        """What it costs in material if this action succeeds: what comes, minus
        what goes. Placing only succeeds on a building when it replaces that one."""
        comes = self._added(a.name, a.x, a.y) if a.kind == "place" else 0.0
        e = entity_at(self.state, a.x, a.y) if a.kind in ("place", "remove") else None
        return comes - (self._added(e["name"], e["x"], e["y"]) if e else 0.0)

    def _added(self, name: str, x: int, y: int) -> float:
        """The material for this one, when it was not there at the start."""
        return 0.0 if (name, x, y) in self.at_start else self.prices.get(name, 0.0)

    def _do(self, a: Action) -> Result:
        if a.kind == "place":
            if a.name not in BUILDINGS:
                return Result(False, "not available")
            return self.w.place(a.name, a.x, a.y, a.direction, a.underground)
        if a.kind == "remove":
            target = entity_at(self.state, a.x, a.y)
            if target and target["name"] == "wooden-chest" and target["contents"]:
                # What is in it would vanish: emptying a chest by magic.
                return Result(False, "not empty")
            return self.w.remove(a.x, a.y)
        if a.kind == "fill":
            # Only what burns coal: coal in a chest would be a delivery by hand.
            target = entity_at(self.state, a.x, a.y)
            if target and "fuel" not in target:
                return Result(False, "does not burn coal")
            return self.w.insert(a.x, a.y, "coal", FILL)
        return Result(False, "unknown action")

    def _observe(self, failed: str | None = None, action: Action | None = None) -> dict:
        """Everything a player could see. The name of the fault is not in here."""
        s = self.situation
        tiles = self.w.tiles()
        self.state = self.w.state()
        return {
            "assignment": {"product": s.product, "chest": list(s.chest)},
            "ground": tiles["ground"],
            "blocked": tiles["blocked"],  # 1: nothing can ever stand here, whatever the reason
            "ores": self.w.ores(),
            "state": self.state,
            "ground_items": self.w.ground_items(),
            "failed": failed,  # why the last action did not work, and where
            "failed_at": [action.x, action.y] if failed else None,
            "actions_left": MAX_ACTIONS - self.actions,
            # The reward it costs to add one, and what removing that one gives back.
            "prices": dict(self.prices),
            # What stood here at the start: free to turn or put back.
            "at_start": [list(e) for e in sorted(self.at_start)],
        }

    def _test(self) -> dict:
        """Does the product keep coming? Three things must all be fresh in the
        counted time, or an old stock would pass for a repair:
          chest  what arrived in the chest of the assignment
          made   what the furnace made (or the drill, when ore is asked)
          mined  the ore from under the drills that are connected to that chest"""
        product, chest, fault = self.situation.product, self.situation.chest, self.situation.fault
        ore, blocked = self._ore(ORES[product]), self.w.tiles()["blocked"]
        trial = TRIALS.get(product, Trial())
        if is_full(entity_at(self.state, *chest), product):
            # Somebody comes for the items: a full chest is no fault, and only then
            # shows whether the rest works (DEC-40).
            self.w.empty_chest(*chest)
        start = self.w.at(*chest)
        self.w.run(trial.travel)
        before, made = Look(self.w.state(), self.w.ores()), self.w.produced(product)
        left = self.w.run_and_count(trial.count, *chest, product)
        after, made = Look(self.w.state(), self.w.ores()), self.w.produced(product) - made
        flow = Flow(product, chest, before, after, self.w.links())

        in_chest = [_count(e, product) for e in (start, *(entity_at(look.state, *chest) for look in (before, after)))]
        if left and not flow.goes_round:
            arrived = in_chest[2] - in_chest[1] + left
        else:
            # Moving its old contents out and back in brings nothing, so the
            # chest must also have gained since "done".
            arrived = in_chest[2] - max(in_chest[:2])
        gained = {"chest": arrived, "made": made, "mined": flow.mined}
        works = min(arrived, gained["made"]) >= trial.enough and flow.mined >= trial.mined
        success = works and not (fault in RIGHT_AS_IS and self.changed)
        useless = [(entity_at(after.state, *t)["name"], *t) for t in flow.useless()]
        # Without a success everything was for nothing. Also what is no longer
        # there: tearing down the factory does not make a failure any better.
        waste = len(useless) if success else max(len(self.at_start), len(after.state))
        line = flow.line_cost(blocked, ore, self.prices["underground-belt"], self.at_start) if success else 0.0
        return {"success": success, "gained": gained, "useless": useless, "waste": waste, "line": line}

    def _ore(self, name: str) -> dict[tuple[int, int], int]:
        return {(o["x"], o["y"]): o["amount"] for o in self.w.ores() if o["name"] == name}


def _count(chest: dict | None, product: str) -> int:
    return chest["contents"].get(product, 0) if chest and chest["name"] == "wooden-chest" else 0
