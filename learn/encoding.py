"""What the network sees: the observation as numbers per tile.

Items are encoded by the part they play in the assignment (the product, the ore
it takes, coal, something else) and not by name, and the product by what must
happen to it. "The chest is full of what is asked" then looks the same for iron
and copper, and another product does not need another network.

Kept sparse: of the 32 x 32 x channels numbers almost all are zero. A batch only
becomes a full tensor on the graphics card.
"""

from __future__ import annotations

import math
from typing import NamedTuple

import numpy as np

from game.chains import PRODUCTS
from tasks.episode import BUILDINGS, MAX_ACTIONS
from tasks.faults import SIZE
from tasks.flow import is_full
from tasks.parts import CHEST_SLOTS, ROOM, STACK, room

DIRECTIONS = (0, 2, 4, 6)
STATUSES = ("working", "normal", "no_fuel", "no_ingredients", "no_minable_resources", "full_output",
            "waiting_for_source_items", "waiting_for_space_in_destination")
REASONS = ("occupied", "empty", "no ore", "wrong ore", "outside the area", "does not burn coal", "not accepted",
           "full", "no chest", "nothing in it", "water", "cliff", "tree", "rock", "blocked", "not available",
           "not empty")
ROLES = ("product", "raw", "coal", "other")
NATURE = {"~": "water", "C": "cliff", "T": "tree"}
ENOUGH_ORE = 50

CHANNELS = (
    "assigned_chest",
    # "blocked": nothing can ever stand here, whatever the reason. Lava must look
    # like something to go around the first time it is seen.
    "blocked", *(f"ground:{k}" for k in NATURE.values()),
    *(f"is:{n}" for n in BUILDINGS), "is:other",
    *(f"direction:{d}" for d in DIRECTIONS),
    # Which edges of its building this tile has: tells the tiles of a large
    # building apart, whatever its size.
    "edge:west", "edge:north", "edge:east", "edge:south",
    "entrance", "exit",
    *(f"status:{s}" for s in STATUSES), "status:other",
    "burns", "no_fuel", "fuel", "burning",
    *(f"holds:{r}" for r in ROLES), "slots", "room", "chest_full",
    "lane:left", "lane:right",
    "ore", "ore_enough", "other_ore",
    *(f"loose:{r}" for r in ROLES),
)
CHANNEL = {name: i for i, name in enumerate(CHANNELS)}
PRICE = 10  # a drill then costs about 0.2, a belt 0.02
GLOBALS = (*(f"price:{n}" for n in BUILDINGS), "furnace_steps", "product_burns", "actions_left",
           *(f"failed:{r}" for r in REASONS), "failed:other")
GLOBAL = {name: i for i, name in enumerate(GLOBALS)}


class Encoded(NamedTuple):
    index: np.ndarray  # int32: channel * SIZE * SIZE + y * SIZE + x
    value: np.ndarray  # float32, the same length
    globals: np.ndarray  # float32, one per name in GLOBALS


def amount(n: float) -> float:
    """1 or 2 ore must differ as clearly as 1000 or 2000."""
    return math.log1p(n) / 8


def roles(item: str, product: str) -> list[str]:
    """Ore can be the product and the raw material at the same time."""
    found = [r for r, name in (("product", product), ("raw", PRODUCTS[product]), ("coal", "coal")) if item == name]
    return found or ["other"]


def by_role(contents: dict[str, int], product: str) -> dict[str, int]:
    total: dict[str, int] = {}
    for item, n in contents.items():
        for role in roles(item, product):
            total[role] = total.get(role, 0) + n
    return total


def slots(contents: dict[str, int]) -> int:
    return sum(-(-n // STACK.get(item, 50)) for item, n in contents.items())


def _of_building(e: dict, product: str) -> dict[str, float]:
    """What is the same on every tile of a building."""
    f = {f"is:{e['name'] if e['name'] in BUILDINGS else 'other'}": 1.0, f"direction:{e['direction']}": 1.0}
    if e.get("underground"):
        f[e["underground"]] = 1.0
    if e.get("status"):
        f[f"status:{e['status'] if e['status'] in STATUSES else 'other'}"] = 1.0
    if "fuel" in e:
        n = sum((e["fuel"] or {}).values())
        f |= {"burns": 1.0, "no_fuel": float(n == 0), "fuel": amount(n), "burning": float("burning" in e)}
    f |= {f"holds:{role}": amount(n) for role, n in by_role(e["contents"], product).items()}
    if e["name"] == "wooden-chest":
        left = room(e["contents"], product)
        f |= {"slots": slots(e["contents"]) / CHEST_SLOTS, "room": min(max(left, 0) / ROOM, 1.0),
              "chest_full": float(is_full(e, product))}
    for side, items in (e.get("lanes") or {}).items():
        f[f"lane:{side}"] = amount(sum((items or {}).values()))
    return f


def _fields(observation: dict) -> dict[tuple[str, int, int], float]:
    product = observation["assignment"]["product"]
    x, y = observation["assignment"]["chest"]
    f: dict[tuple[str, int, int], float] = {("assigned_chest", x, y): 1.0}
    for y, row in enumerate(observation["ground"]):
        for x, c in enumerate(row):
            if observation["blocked"][y][x] == "1":
                f["blocked", x, y] = 1.0
            if c in NATURE:
                f[f"ground:{NATURE[c]}", x, y] = 1.0
    for e in observation["state"]:
        same = _of_building(e, product)
        for j in range(e["h"]):
            for i in range(e["w"]):
                edges = {"west": i == 0, "north": j == 0, "east": i == e["w"] - 1, "south": j == e["h"] - 1}
                here = same | {f"edge:{k}": 1.0 for k, on in edges.items() if on}
                f |= {(name, e["x"] + i, e["y"] + j): v for name, v in here.items()}
    for o in observation["ores"]:
        if o["name"] == PRODUCTS[product]:
            f["ore", o["x"], o["y"]] = amount(o["amount"])
            f["ore_enough", o["x"], o["y"]] = min(o["amount"] / ENOUGH_ORE, 1.0)
        else:
            f["other_ore", o["x"], o["y"]] = amount(o["amount"])
    loose: dict[tuple[str, int, int], int] = {}
    for g in observation["ground_items"]:
        for role in roles(g["name"], product):
            key = f"loose:{role}", g["x"], g["y"]
            loose[key] = loose.get(key, 0) + g["count"]
    return f | {key: amount(n) for key, n in loose.items()}


def _globals(observation: dict) -> np.ndarray:
    g = np.zeros(len(GLOBALS), np.float32)
    product, failed = observation["assignment"]["product"], observation["failed"]
    for name, price in observation["prices"].items():
        g[GLOBAL[f"price:{name}"]] = price * PRICE
    # How many times the ore goes through a furnace before it is the product.
    g[GLOBAL["furnace_steps"]] = PRODUCTS[product] != product
    g[GLOBAL["product_burns"]] = product == "coal"
    g[GLOBAL["actions_left"]] = observation["actions_left"] / MAX_ACTIONS
    if failed:
        g[GLOBAL[f"failed:{failed if failed in REASONS else 'other'}"]] = 1
    return g


def encode(observation: dict) -> Encoded:
    ground = observation["ground"]
    if len(ground) != SIZE or any(len(row) != SIZE for row in ground):
        raise ValueError(f"the network looks at {SIZE}x{SIZE} tiles")
    index, value = [], []
    for (name, x, y), v in _fields(observation).items():
        if v and 0 <= x < SIZE and 0 <= y < SIZE:
            index.append((CHANNEL[name] * SIZE + y) * SIZE + x)
            value.append(v)
    return Encoded(np.array(index, np.int32), np.array(value, np.float32), _globals(observation))
