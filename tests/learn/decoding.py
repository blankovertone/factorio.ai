"""The way back from the encoding to an observation, to prove that nothing the
script needs is lost. Names are gone on purpose: iron and copper look the same,
so every ore comes back as iron ore, what is smelted once as an iron plate (also a
brick), twice as steel, and what the assignment has no use for as "something
else"."""

import math

import numpy as np

from learn.encoding import (CHANNEL, CHANNELS, DIRECTIONS, FAR, GLOBAL, GLOBALS, PRICE, REASONS, STATUSES, Encoded, slots)
from tasks.episode import BUILDINGS, MAX_ACTIONS
from tasks.faults import SIZE
from tasks.flow import is_full
from tasks.parts import CHEST_SLOTS

ELSE = "something else"
SMELTED = ("iron-ore", "iron-plate", "steel-plate")


def _number(v: float) -> int:
    return round(math.expm1(float(v) * 8))


def _input(product: str, steps: float) -> str:
    """What is this many steps (as encoded) away from the product."""
    return SMELTED[SMELTED.index(product) - round(steps * FAR)] if product in SMELTED else product


def _contents(value, prefix: str, product: str) -> dict[str, int]:
    # On the ground it does not say how far an input is; nothing uses that yet.
    # In a furnace with ore and plates they are one number; so is what decodes.
    steps = value("steps:most") if prefix == "holds" else 0
    names = {"product": product, "input": _input(product, steps or 1 / FAR), "fuel": "coal", "other": ELSE}
    return {name: _number(value(f"{prefix}:{role}")) for role, name in names.items() if value(f"{prefix}:{role}")}


def _building(value, x: int, y: int, product: str) -> dict:
    name = next((n for n in BUILDINGS if value(f"is:{n}")), ELSE)
    size = 2 if name in ("burner-mining-drill", "stone-furnace") else 1
    e = {"name": name, "x": x, "y": y, "w": size, "h": size,
         "direction": next(d for d in DIRECTIONS if value(f"direction:{d}")),
         "contents": _contents(value, "holds", product)}
    for end in ("entrance", "exit"):
        if value(end):
            e["underground"] = end
    for status in STATUSES:
        if value(f"status:{status}"):
            e["status"] = status
    if value("burns"):
        e["fuel"] = {} if value("no_fuel") else {"coal": _number(value("fuel"))}
    if name == "wooden-chest":
        used = round(value("slots") * CHEST_SLOTS)
        extra = used - slots(e["contents"])  # several kinds of other items
        e["contents"] |= {f"{ELSE} {i}": 1 for i in range(extra)}
        assert slots(e["contents"]) == used and value("chest_full") == is_full(e, product)
    return e


def decode(encoded: Encoded) -> dict:
    field = np.zeros(len(CHANNELS) * SIZE * SIZE, np.float32)
    field[encoded.index] = encoded.value
    field = field.reshape(len(CHANNELS), SIZE, SIZE)
    g = {name: encoded.globals[i] for name, i in GLOBAL.items()}
    assert len(encoded.globals) == len(GLOBALS)
    product = "coal" if g["product_is_fuel"] else SMELTED[round(float(g["steps"]) * FAR)]
    (chest_y,), (chest_x,) = np.nonzero(field[CHANNEL["assigned_chest"]])
    letters = {"ground:water": "~", "ground:cliff": "C", "ground:tree": "T"}
    failed_at = [[int(x), int(y)] for y, x in zip(*np.nonzero(field[CHANNEL["failed_here"]]), strict=True)]
    at_start = [[n, int(x), int(y)] for n in BUILDINGS
                for y, x in zip(*np.nonzero(field[CHANNEL[f"at_start:{n}"]]), strict=True)]
    ground, blocked = ([[c] * SIZE for _ in range(SIZE)] for c in ".0")
    state, ores, loose = [], [], []
    for y in range(SIZE):
        for x in range(SIZE):
            def value(name: str, x=x, y=y) -> float:
                return float(field[CHANNEL[name], y, x])
            if value("blocked"):
                blocked[y][x] = "1"
            ground[y][x] = next((c for name, c in letters.items() if value(name)), ".")
            if value("edge:west") and value("edge:north"):
                state.append(_building(value, x, y, product))
            if value("ore"):
                ores.append({"name": _input(product, value("ore_steps")), "x": x, "y": y, "amount": _number(value("ore"))})
            if value("other_ore"):
                ores.append({"name": ELSE, "x": x, "y": y, "amount": _number(value("other_ore"))})
            loose += [{"name": n, "x": x, "y": y, "count": c} for n, c in _contents(value, "loose", product).items()]
    return {"assignment": {"product": product, "chest": [int(chest_x), int(chest_y)]},
            "ground": ["".join(row) for row in ground], "blocked": ["".join(row) for row in blocked], "ores": ores, "state": state, "ground_items": loose,
            "failed": next((r for r in REASONS if g[f"failed:{r}"]), None),
            "failed_at": failed_at[0] if failed_at else None, "at_start": sorted(at_start),
            "steps": {_input(product, n / FAR): n for n in range(round(float(g["steps"]) * FAR) + 1)}, "fuels": ["coal"],
            # Prices are a whole number of thousandths or halves of it.
            "prices": {n: round(float(g[f"price:{n}"]) / PRICE, 5) for n in BUILDINGS},
            "actions_left": round(float(g["actions_left"]) * MAX_ACTIONS)}
