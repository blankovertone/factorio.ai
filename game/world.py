"""The building area: place, insert, let time pass and see what happens."""

from __future__ import annotations

import copy
import json
import operator
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from game.rcon import Rcon

LUA = Path(__file__).resolve().parent / "lua"
NORTH, EAST, SOUTH, WEST = 0, 2, 4, 6
# A burner inserter needs over 40 ticks from one side to the other, with something
# in its hand on the way out and nothing on the way back. Looking this often
# misses neither. Faster inserters would need a shorter time.
HAND_TICKS = 20
LAY_MARGIN = 5  # MARGIN in common.lua
EXPECTED_VERSION = "1.1.110"


class GameError(Exception):
    """The command itself broke. A failed build action is not a GameError."""


@dataclass(frozen=True)
class Ore:
    name: str
    x: int
    y: int
    w: int
    h: int
    amount: int = 1000


@dataclass(frozen=True)
class Result:
    """`reason` says why an action failed. With insert, `count` is how many
    really went in; fewer than asked is still ok, with reason "full"."""
    ok: bool
    reason: str | None = None
    output: tuple[int, int] | None = None
    input: tuple[int, int] | None = None
    count: int | None = None


def _whole(value: object) -> int | None:
    """The value as an int, also when it is a NumPy integer. None if it is not
    a whole number: 2.0 would silently hide a mistake in the caller."""
    try:
        return operator.index(value)
    except TypeError:
        return None


@lru_cache
def _read_lua(name: str) -> str:
    return (LUA / f"{name}.lua").read_text(encoding="utf-8")


class World:
    """Rectangular building area starting at (x0, y0). Positions in actions are
    tiles inside the area; (0, 0) is the top-left one.

    Connecting freezes time. With `as_is` everything stays as it is, time
    included: for looking at a server where somebody is watching."""

    # game.speed during run(): at most 60 x this many ticks per second. A server
    # on a core of its own can go faster: training sets World.speed = 10_000.
    speed: float = 1000

    def __init__(self, rcon: Rcon, x0: int = 8, y0: int = -16, width: int = 32, height: int = 32,
                 surface: str = "nauvis", as_is: bool = False):
        self.rcon = rcon
        self.surface = surface
        self.x0, self.y0 = x0, y0
        self.area = {"x": x0, "y": y0, "w": width, "h": height}
        # Factorio answers the first Lua command on a map with nothing but a
        # warning, so we let that first one go to waste.
        rcon.command("/silent-command rcon.print('')")
        version = self._lua("setup", as_is=as_is)["version"]
        if version != EXPECTED_VERSION:
            raise GameError(f"Factorio {version} instead of {EXPECTED_VERSION}")

    @property
    def is_natural(self) -> bool:
        return self.surface != "nauvis"

    @classmethod
    def map(cls, rcon: Rcon, number: int, size: int = 64, as_is: bool = False,
            resource: str = "iron-ore") -> World:
        """A real Factorio map, with the area around the nearest ore of this
        kind. The same number always gives the same map, whatever the kind, as if
        nobody ever built on it. Only with `as_is` it keeps what is there."""
        # Each kind has a surface of its own: areas of the same map can overlap,
        # and one would not be fresh after building on the other.
        surface = f"map-{number}-{size}" + ("" if resource == "iron-ore" else f"-{resource}")
        w = cls(rcon, width=size, height=size, surface=surface, as_is=as_is)
        # Neighbouring seeds sometimes give the same map (F61).
        r = w._lua("map", seed=number * 1000, size=size, resource=resource)
        if not r["ok"]:
            raise GameError(f"map {number}: {r['reason']}")
        w.x0, w.y0 = r["x"], r["y"]
        w.area |= {"x": w.x0, "y": w.y0}
        if not as_is:
            w.clear()
        return w

    def generated(self, number: int, size: int = 448) -> dict:
        """What the game generates on map `number` in a square around its start,
        and nothing stays open: many open maps slow a server down (F66). Has the
        "ground", "ore" and "blocked" of tiles(), "water" by kind, and "ores"
        (name, x, y, amount) and "things": trees and rocks (name, x, y),
        with exact positions. The same number gives the map of
        World.map(); rarely a single tree differs."""
        w = copy.copy(self)
        w.surface = f"generated-{number}"
        w.x0 = w.y0 = -size // 2
        w.area = {"x": w.x0, "y": w.y0, "w": size, "h": size}
        try:
            found = w._lua("land", area=w.area, seed=number * 1000)
            return w.tiles() | {k: list(found[k] or []) for k in ("water", "ores", "things")}
        finally:
            w._lua("forget")
            self.run(1)  # a surface disappears at the end of the tick

    def on_land(self) -> World:
        """The same server, but a field of the same size on which lay() puts real
        terrain. The grass field stays as it is."""
        w = copy.copy(self)
        w.surface = "land"
        w.x0, w.y0 = -(self.area["w"] // 2), -(self.area["h"] // 2)
        w.area = self.area | {"x": w.x0, "y": w.y0}
        return w

    def lay(self, x: int, y: int, water: list[str], ores: list, things: list) -> None:
        """Makes the field a piece of a real map, cut out of generated() at (x, y),
        with LAY_MARGIN tiles around it in `water`. Positions count from the
        field."""
        if self.surface != "land":
            raise GameError("only the field of on_land() can be laid")
        self._lua("run_ticks", ticks=0, speed=1000)
        # The game moves a cliff to its own grid of 4x4 tiles, so the field must
        # lie on that grid the way it did on the map.
        self.x0, self.y0 = -(self.area["w"] // 8) * 4 + x % 4, -(self.area["h"] // 8) * 4 + y % 4
        self.area |= {"x": self.x0, "y": self.y0}
        r = self._lua("lay", area=self.area, water=water, ores=ores, things=things)
        if not r["ok"]:
            raise GameError(r["reason"])

    def terrain(self) -> tuple[list[str], list[str]]:
        """Two small maps of the area, one character per tile.
        Ground: . free, ~ water, T tree or rock, C cliff, # building. A building
        always fits on free tiles; next to a T or C there may be a bit more room.
        Ore:    . none, i iron, c copper, k coal, s stone, u uranium, o oil."""
        r = self.tiles()
        return r["ground"], r["ore"]

    def tiles(self) -> dict[str, list[str]]:
        """The "ground" and "ore" of terrain(), and "blocked": 1 where nothing can
        ever be built, 0 elsewhere. That does not depend on the letters: 1 is
        whatever is in the way and cannot be removed."""
        r = self._lua("terrain", area=self.area)
        return {k: r[k] for k in ("ground", "ore", "blocked")}

    def clear(self) -> None:
        """Removes what was built, items on the ground and pollution. A real map
        becomes exactly as it was; on the grass field mined ore stays mined, so
        use reset() there."""
        self._lua("run_ticks", ticks=0, speed=1000)
        self._lua("clear", area=self.area)

    def reset(self, ore: list[Ore] = ()) -> None:
        """Flattens the area to empty grass with only the given ore patches.
        A wrong ore list raises a GameError and changes nothing."""
        if self.is_natural:
            raise GameError("a real map is never flattened; use clear()")
        self._lua("run_ticks", ticks=0, speed=1000)
        patches = [{"name": o.name, "x": o.x + self.x0, "y": o.y + self.y0, "w": o.w, "h": o.h,
                    "amount": o.amount} for o in ore]
        r = self._lua("reset", area=self.area, ore=patches)
        if not r["ok"]:
            raise GameError(r["reason"])

    def place(self, name: str, x: int, y: int, direction: int = NORTH,
              underground: str | None = None, input_priority: str | None = None,
              output_priority: str | None = None) -> Result:
        """`underground` is "entrance" (default) or "exit", only for an
        underground belt. Both ends get the direction in which items travel.
        The priorities, "left" or "right" in that direction, are only for a
        splitter: that side goes first. Without them it shares equally.

        On a building of ours with the same name and tiles it turns that one,
        which keeps what is in it. A belt and an underground end replace each
        other; what lay on the old one is gone. Anything else is "occupied",
        also the same thing in the same direction."""
        direction = _whole(direction)
        if direction not in (NORTH, EAST, SOUTH, WEST):
            return Result(False, "invalid direction")
        return self._action("place", name=name, x=x, y=y, direction=direction, underground=underground,
                            input_priority=input_priority, output_priority=output_priority)

    def add_obstacle(self, kind: str, x: int, y: int, direction: int = NORTH) -> Result:
        """Puts a "tree", "water", "cliff" or "assembler" in the way on purpose, on
        the grass field; reset() removes it. The assembler belongs to somebody
        else; it covers 3x3 tiles from (x, y) and is not in state(). A cliff
        covers more tiles than (x, y) and only fits on the game's own grid of 4x4
        tiles; it runs along `direction`."""
        if self.is_natural:
            raise GameError("a real map has its own obstacles")
        direction = _whole(direction)
        if direction not in (NORTH, EAST, SOUTH, WEST):
            return Result(False, "invalid direction")
        return self._action("obstacle", kind=kind, x=x, y=y, direction=direction)

    def remove(self, x: int, y: int) -> Result:
        """Takes away the building, tree or rock on this tile, one at a time.
        Water, cliffs and buildings of somebody else stay: reason "water",
        "cliff" or "not yours"."""
        return self._action("remove", x=x, y=y)

    def insert(self, x: int, y: int, item: str, count: int) -> Result:
        count = _whole(count)
        if count is None or not 1 <= count < 2**31:
            return Result(False, "invalid count")
        return self._action("insert", x=x, y=y, item=item, count=count)

    def empty_chest(self, x: int, y: int) -> Result:
        """Makes a chest empty without taking it away; `count` is how many items
        were in it. They disappear. Reasons: "no chest" or "nothing in it"."""
        return self._action("empty_chest", x=x, y=y)

    def state(self) -> list[dict]:
        """Every building: name, x, y, w, h, direction, contents (everything in
        it together) and, where it applies:
          status      why it is idle, or "working"
          fuel, input, output   what is in each of those inventories
          burning     {"item", "joules"}: the piece of fuel now in the fire
          recipe, progress      what is being made, and how far (0 to 1)
          fluids      amount per fluid
          lanes       {"left", "right"} of a belt, seen in its direction
          underground "entrance" or "exit"
          input_priority, output_priority   "left" or "right", if a splitter has one
        Ore and loose items are not in here: see ores() and ground_items()."""
        entities = self._lua("state", area=self.area)["entities"] or []
        for e in entities:
            e["x"] -= self.x0
            e["y"] -= self.y0
            e["contents"] = e["contents"] or {}
        return list(entities)

    def ores(self) -> list[dict]:
        """Every ore tile: name, x, y and exact amount."""
        return self._found("ores")

    def ground_items(self) -> list[dict]:
        """Items lying loose on the ground: name, x, y and count."""
        return self._found("ground_items")

    def _found(self, script: str) -> list[dict]:
        found = list(self._lua(script, area=self.area)["found"] or [])
        for f in found:
            f["x"] -= self.x0
            f["y"] -= self.y0
        return found

    def links(self) -> list[tuple[tuple[int, int], tuple[int, int]]]:
        """(from, to) for every two buildings of which the first hands its items to
        the second, by their top-left tiles, as the game connects them."""
        links = self._lua("links", area=self.area)["links"] or []
        return [((x1 - self.x0, y1 - self.y0), (x2 - self.x0, y2 - self.y0)) for x1, y1, x2, y2 in links]

    def raw_material(self, names: list[str]) -> dict[str, float]:
        """Ore, stone, coal and wood in one of each item, by the game's recipes."""
        r = self._lua("raw_material", names=list(names))
        if not r["ok"]:
            raise GameError(r["reason"])
        return r["amounts"]

    def recipes(self) -> tuple[dict[str, list[str]], list[str]]:
        """What goes into every item that has a recipe of its own name, and which
        items burn in a burner drill, burner inserter or stone furnace."""
        r = self._lua("recipes")
        return r["made_from"], r["fuels"]

    def belt_specs(self, name: str) -> dict[str, float]:
        """"speed" in tiles per tick, and for an underground belt "reach": how many
        tiles its exit can be from its entrance."""
        r = self._lua("belt_specs", name=name)
        if not r["ok"]:
            raise GameError(r["reason"])
        return {k: r[k] for k in ("speed", "reach") if k in r}

    def at(self, x: int, y: int) -> dict | None:
        for e in self.state():
            if e["x"] <= x < e["x"] + e["w"] and e["y"] <= y < e["y"] + e["h"]:
                return e
        return None

    def run(self, ticks: int, speed: float | None = None) -> None:
        """Lets exactly `ticks` ticks pass; after that time is frozen again."""
        if ticks <= 0:
            return
        speed = speed or self.speed
        self._lua("run_ticks", ticks=ticks, speed=speed)
        deadline = time.monotonic() + 30 + ticks / 60
        left = ticks
        while left > 0:
            if time.monotonic() > deadline:
                raise GameError(f"{ticks} ticks take too long")
            # Every question slows the server down (F63), so do not ask while it
            # cannot be done yet. A sleep under a millisecond takes longer than
            # asked and would make short runs slower.
            soonest = left / (60 * speed)
            if soonest > 0.001:
                time.sleep(soonest)
            left = self._lua("ticks_left")["left"]

    def run_and_count(self, ticks: int, x: int, y: int, item: str) -> int:
        """Like run(), and counts how many of this item inserters take out of the
        building at (x, y) meanwhile. The game keeps no such count itself."""
        def hands() -> list[int]:
            r = self._lua("hands", area=self.area, x=x + self.x0, y=y + self.y0, item=item)
            return list(r["hands"] or [])

        before, taken = hands(), 0
        if not before:
            self.run(ticks)
            return 0
        while ticks > 0:
            self.run(min(ticks, HAND_TICKS))
            ticks -= HAND_TICKS
            after = hands()
            taken += sum(max(0, n - m) for m, n in zip(before, after))
            before = after
        return taken

    def tick(self) -> int:
        return self._lua("ticks_left")["tick"]

    def produced(self, item: str) -> int:
        """How many of this item drills and machines ever made on this server."""
        return self._lua("produced", item=item)["count"]

    def resume(self) -> None:
        self._lua("resume")

    def say(self, text: str) -> None:
        self._lua("say", text=text)

    def label(self, text: str, x: int, y: int) -> None:
        """Readable text in the game with its top-left at (x, y), until reset()."""
        self._lua("label", text=text, x=x + self.x0, y=y + self.y0)

    def spectate(self, x: int | None = None, y: int | None = None) -> int:
        """Moves everyone connected to (x, y), or the centre, as a spectator."""
        x = self.area["w"] // 2 if x is None else x
        y = self.area["h"] // 2 if y is None else y
        return self._lua("spectate", x=x + self.x0, y=y + self.y0)["count"]

    def _action(self, script: str, x: int, y: int, **args) -> Result:
        x, y = _whole(x), _whole(y)
        if x is None or y is None:
            return Result(False, "invalid position")
        r = self._lua(script, area=self.area, x=x + self.x0, y=y + self.y0, **args)

        def spot(key: str) -> tuple[int, int] | None:
            return (r[key]["x"] - self.x0, r[key]["y"] - self.y0) if key in r else None

        return Result(r["ok"], r.get("reason"), spot("output"), spot("input"), r.get("count"))

    def _lua(self, script: str, **args) -> dict:
        text = json.dumps({"surface": self.surface, **args})
        code = (f"/silent-command local a = game.json_to_table([==[{text}]==])\n"
                "local ok, r = pcall(function()\n"
                f"{_read_lua('common')}\n{_read_lua(script)}\nend)\n"
                "rcon.print(game.table_to_json(ok and r or {lua_error = tostring(r)}))")
        reply = self.rcon.command(code).strip()
        try:
            r = json.loads(reply)
        except ValueError:
            raise GameError(f"{script}: {reply or 'empty reply'}") from None
        if "lua_error" in r:
            raise GameError(f"{script}: {r['lua_error']}")
        return r
