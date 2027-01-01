"""Real Factorio terrain for learning task 1, step 3: a library of whole maps as
the game generates them, from which every situation cuts its own field.

    python -m tasks.lands            collect what is missing (2 seconds a map)

The library is not in git. Collecting it again, in another order, gave the same
map for 308 of the 310; two differed in a tree and in the end of a cliff. Copy
runs/lands-no-cliffs when two computers must play exactly the same episodes."""

from __future__ import annotations

import json
import lzma
from dataclasses import dataclass
from functools import cached_property, lru_cache
from pathlib import Path

import numpy as np

from game.chains import ORE_LETTERS, Tile
from game.server import Server
from game.world import LAY_MARGIN, World

# "lands" holds the same maps with cliffs, on which F78 to F84 were measured.
LIBRARY = Path(__file__).resolve().parent.parent / "runs" / "lands-no-cliffs"
SIZE = 448
# Which maps belong to which seeds. The borders are those of learn/seeds.py: a
# network must be tested on maps it never saw a piece of. Map number n is
# Factorio seed 1000 n; maps 1 to 10 are those of game.watch.
MAPS = {
    "measure": (range(0, 1_000_000), range(1, 61)),
    "train": (range(1_000_000, 3_000_000), range(1001, 1161)),
    "validation": (range(3_000_000, 4_000_000), range(3001, 3031)),
    "test": (range(4_000_000, 5_000_000), range(4001, 4061)),
}


def maps_for(seed: int) -> range:
    for seeds, maps in MAPS.values():
        if seed in seeds:
            return maps
    raise ValueError(f"no maps for seed {seed}")


class Land:
    """One map. Arrays are indexed [y, x]."""

    def __init__(self, number: int, found: dict):
        self.number, self.found = number, found
        self.ground = np.array([list(row) for row in found["ground"]])
        self.blocked = np.array([list(row) for row in found["blocked"]]) == "1"
        self.ore = np.array([list(row) for row in found["ore"]])
        self.amount = np.zeros(self.ground.shape, np.int64)
        for _, x, y, amount in found["ores"]:
            if int(y) < len(self.amount) and int(x) < len(self.amount):  # oil on the edge can have its middle outside
                self.amount[int(y), int(x)] += amount
        self._places = {k: np.array([(o[1], o[2]) for o in found[k]]).reshape(-1, 2) for k in ("ores", "things")}

    def near(self, kind: str, x: int, y: int, size: int) -> list[list]:
        """The ores or things in this field and the strip around it, by their
        position in the field."""
        at = self._places[kind] - (x, y)
        inside = ((at >= -LAY_MARGIN) & (at < size + LAY_MARGIN)).all(axis=1)
        return [[name, px - x, py - y, *more] for name, px, py, *more in (self.found[kind][i] for i in np.nonzero(inside)[0])]

    @cached_property
    def _drills(self) -> dict[str, np.ndarray]:
        return {}

    def drills(self, ore: str, least: int) -> np.ndarray:
        """Every (x, y) where a burner drill digs up this ore only, at least this
        much. One tile of it is enough."""
        if ore not in self._drills:
            def under(grid: np.ndarray) -> np.ndarray:
                return grid[:-1, :-1] + grid[1:, :-1] + grid[:-1, 1:] + grid[1:, 1:]
            mine = self.ore == ORE_LETTERS[ore]
            good = ((under(self.amount * mine) >= least) & (under(((self.ore != ".") & ~mine).astype(int)) == 0)
                    & (under(self.blocked.astype(int)) == 0))
            y, x = np.nonzero(good)
            self._drills[ore] = np.stack([x, y], axis=1)
        return self._drills[ore]


@dataclass(frozen=True)
class Cut:
    """The field of a situation: which piece of which map. `spent` is ore that was
    mined before: the tile in the field, and what is left there."""
    number: int
    x: int
    y: int
    size: int
    spent: tuple[tuple[Tile, int], ...] = ()

    def _rows(self, grid: np.ndarray) -> list[str]:
        return ["".join(row) for row in grid[self.y:self.y + self.size, self.x:self.x + self.size]]

    @property
    def ground(self) -> list[str]:
        return self._rows(load(self.number).ground)

    @property
    def blocked(self) -> np.ndarray:
        return load(self.number).blocked[self.y:self.y + self.size, self.x:self.x + self.size]

    def lay(self, w: World) -> None:
        land, m = load(self.number), LAY_MARGIN
        ores = land.near("ores", self.x, self.y, self.size)
        left = dict(self.spent)
        for o in ores:
            o[3] = left.get((int(o[1] // 1), int(o[2] // 1)), o[3])
        w.lay(self.x, self.y, [row[self.x - m:self.x + self.size + m] for row in land.found["water"][self.y - m:self.y + self.size + m]],
              ores, land.near("things", self.x, self.y, self.size))


def _file(number: int) -> Path:
    return LIBRARY / f"{number}.json.xz"


@lru_cache(maxsize=20)  # 6 MB each, in every playing process; reading one again takes 0.04 s
def load(number: int) -> Land:
    try:
        return Land(number, json.loads(lzma.decompress(_file(number).read_bytes())))
    except FileNotFoundError:
        raise FileNotFoundError(f"map {number} is not collected yet: run python -m tasks.lands") from None


def collect(world: World, numbers: list[int]) -> None:
    LIBRARY.mkdir(parents=True, exist_ok=True)
    for number in numbers:
        found = world.generated(number, SIZE)
        unfinished = _file(number).with_suffix(".part")
        unfinished.write_bytes(lzma.compress(json.dumps(found).encode()))
        unfinished.replace(_file(number))


def main(name: str = "lands", game_port: int = 34560, rcon_port: int = 27460) -> None:
    missing = [n for _, maps in MAPS.values() for n in maps if not _file(n).exists()]
    print(f"{len(missing)} maps to collect")
    if missing:
        server = Server(name, game_port, rcon_port)
        try:
            collect(World(server.start()), missing)
        finally:
            server.stop()


if __name__ == "__main__":
    main()
