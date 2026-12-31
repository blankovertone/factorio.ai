"""The building area: place, insert, let time pass and see what happens."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from game.rcon import Rcon

LUA = Path(__file__).resolve().parent / "lua"
NORTH, EAST, SOUTH, WEST = 0, 2, 4, 6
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
    ok: bool
    reason: str | None = None
    output: tuple[int, int] | None = None
    input: tuple[int, int] | None = None
    count: int | None = None


@lru_cache
def _read_lua(name: str) -> str:
    return (LUA / f"{name}.lua").read_text(encoding="utf-8")


class World:
    """Rectangular building area starting at (x0, y0). Positions in actions are
    tiles inside the area; (0, 0) is the top-left one.

    Connecting freezes time. With `as_is` everything stays as it is, time
    included: for looking at a server where somebody is watching."""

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
    def map(cls, rcon: Rcon, number: int, size: int = 64, as_is: bool = False) -> World:
        """A real Factorio map, with the area around the nearest iron ore.
        The same number always gives the same map, as if nobody ever built on
        it. Only with `as_is` it keeps what is there."""
        w = cls(rcon, width=size, height=size, surface=f"map-{number}-{size}", as_is=as_is)
        # Neighbouring seeds sometimes give the same map (F61).
        r = w._lua("map", seed=number * 1000, size=size)
        if not r["ok"]:
            raise GameError(f"map {number}: {r['reason']}")
        w.x0, w.y0 = r["x"] - size // 2, r["y"] - size // 2
        w.area |= {"x": w.x0, "y": w.y0}
        if not as_is:
            w.clear()
        return w

    def terrain(self) -> tuple[list[str], list[str]]:
        """Two small maps of the area, one character per tile.
        Ground: . free, ~ water, T tree/rock/cliff, # building.
        Ore:    . none, i iron, c copper, k coal, s stone, u uranium, o oil."""
        r = self._lua("terrain", area=self.area)
        return r["ground"], r["ore"]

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

    def place(self, name: str, x: int, y: int, direction: int = NORTH) -> Result:
        return self._action("place", name=name, x=x, y=y, direction=direction, area=self.area)

    def remove(self, x: int, y: int) -> Result:
        return self._action("remove", x=x, y=y)

    def insert(self, x: int, y: int, item: str, count: int) -> Result:
        return self._action("insert", x=x, y=y, item=item, count=count)

    def state(self) -> list[dict]:
        entities = self._lua("state", area=self.area)["entities"] or []
        for e in entities:
            e["x"] -= self.x0
            e["y"] -= self.y0
            e["contents"] = e["contents"] or {}
        return list(entities)

    def at(self, x: int, y: int) -> dict | None:
        for e in self.state():
            if e["x"] <= x < e["x"] + e["w"] and e["y"] <= y < e["y"] + e["h"]:
                return e
        return None

    def run(self, ticks: int, speed: float = 1000) -> None:
        """Lets exactly `ticks` ticks pass; after that time is frozen again."""
        if ticks <= 0:
            return
        self._lua("run_ticks", ticks=ticks, speed=speed)
        deadline = time.monotonic() + 30 + ticks / 60
        while self._lua("ticks_left")["left"] > 0:
            if time.monotonic() > deadline:
                raise GameError(f"{ticks} ticks take too long")

    def tick(self) -> int:
        return self._lua("ticks_left")["tick"]

    def resume(self) -> None:
        self._lua("resume")

    def say(self, text: str) -> None:
        self._lua("say", text=text)

    def spectate(self, x: int | None = None, y: int | None = None) -> int:
        """Moves everyone connected to (x, y), or the centre, as a spectator."""
        x = self.area["w"] // 2 if x is None else x
        y = self.area["h"] // 2 if y is None else y
        return self._lua("spectate", x=x + self.x0, y=y + self.y0)["count"]

    def _action(self, script: str, **args) -> Result:
        r = self._lua(script, **{**args, "x": args["x"] + self.x0, "y": args["y"] + self.y0})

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
