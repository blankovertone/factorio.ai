"""Which buildings took part in the delivery during the counted minute.

A belt has one way out, so what a working drill puts on it passes every belt up
to the inserter that takes it off. So it is enough to know how the buildings are
connected (the game says that) and which machines worked: those burned coal. A
building took part when it lies on a way from a working drill to the chest of
the assignment.
"""

from __future__ import annotations

from collections import defaultdict
from typing import NamedTuple

from game.chains import ORES, Tile
from tasks.line import BELTS, bend, dry, passage
from tasks.parts import BURNS, ROOM, SMELTS_INTO, room

Stop = tuple[Tile, str]  # a building and what passes through it


class Look(NamedTuple):
    """The field at one moment."""
    state: list[dict]
    ores: list[dict]


def _fire(e: dict) -> tuple:
    return e["fuel"], (e.get("burning") or {}).get("joules", 0)


class Flow:
    def __init__(self, product: str, chest: Tile, before: Look, after: Look, links: list[tuple[Tile, Tile]]):
        self.product, self.ore, self.chest = product, ORES[product], chest
        self.at = {(e["x"], e["y"]): e for e in after.state}
        old = {(e["x"], e["y"]): e for e in before.state}
        self.worked = {t for t, e in self.at.items() if e["name"] not in BURNS or _fire(e) != _fire(old[t])}
        self.next: dict[Tile, list[Tile]] = defaultdict(list)
        for start, end in links:
            self.next[start].append(end)
        self._amounts = [{(o["x"], o["y"]): o["amount"] for o in look.ores if o["name"] == self.ore}
                         for look in (before, after)]
        self.route = self._find_route()
        self.mined = sum(self._mined(t) for t in self.route if self.at[t]["name"] == "burner-mining-drill")
        # Items that can come back would be counted again and again.
        self.goes_round = chest in self._find_outflow()

    def _mined(self, drill: Tile) -> int:
        x, y = drill
        before, after = (sum(amounts.get((x + i, y + j), 0) for i in (0, 1) for j in (0, 1))
                         for amounts in self._amounts)
        return before - after

    def _after(self, stop: Stop) -> list[Stop]:
        tile, item = stop
        if tile == self.chest:
            return []  # delivered
        found = []
        for t in self.next[tile]:
            if t not in self.worked:
                continue
            if self.at[t]["name"] != "stone-furnace":
                found.append((t, item))
            elif item != self.product and item in SMELTS_INTO:
                found.append((t, SMELTS_INTO[item]))
        return found

    def _find_route(self) -> set[Tile]:
        came_from: dict[Stop, set[Stop]] = defaultdict(set)
        todo = [(t, self.ore) for t, e in self.at.items()
                if e["name"] == "burner-mining-drill" and t in self.worked and self._mined(t) > 0]
        seen = set(todo)
        while todo:
            stop = todo.pop()
            for following in self._after(stop):
                came_from[following].add(stop)
                if following not in seen:
                    seen.add(following)
                    todo.append(following)
        end = self.chest, self.product
        if end not in seen:
            return set()
        todo, on_the_way = [end], {end}
        while todo:
            for stop in came_from[todo.pop()] - on_the_way:
                on_the_way.add(stop)
                todo.append(stop)
        return {tile for tile, _ in on_the_way}

    def _find_outflow(self) -> set[Tile]:
        """Everything that gets items out of the chest."""
        todo, found = [self.chest], set()
        while todo:
            for t in self.next[todo.pop()]:
                if t in self.worked and t not in found:
                    found.add(t)
                    todo.append(t)
        return found

    def useless(self) -> list[Tile]:
        """What stands here and took no part."""
        return sorted(t for t in self.at if t not in self.route)

    def line_cost(self, blocked: list[str], ore: dict[Tile, int], end: float, at_start: set[tuple]) -> float:
        """The price of how the route looks, see line.py."""
        drills = [t for t in self.route if self.at[t]["name"] == "burner-mining-drill"]
        total = sum(dry(t, ore, len(drills) == 1 and ("burner-mining-drill", *t) not in at_start) for t in drills)
        for a in self.route:
            for b in self.next[a]:
                one, two = self.at[a], self.at[b]
                if b in self.route and one["name"] in BELTS and two["name"] in BELTS:
                    if one.get("underground") == "entrance":
                        total += passage(a, b, blocked, end)
                    else:
                        total += bend(one["direction"], two["direction"])
        return total


def is_full(chest: dict | None, product: str) -> bool:
    return bool(chest) and chest["name"] == "wooden-chest" and room(chest["contents"], product) < ROOM
