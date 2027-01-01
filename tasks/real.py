"""Learning task 1, step 3: the same faults on real terrain. Step 4: two of them.

A chain gets a random shape, and then a random place on a map where the game put
the ore. Trees in its way are cut down, as a player would; water is
not. An obstacle is a tree that was already there, so that chain never worked."""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import replace

import numpy as np

from game import chains
from game.chains import Part, Tile
from game.world import LAY_MARGIN, Ore
from tasks import faults
from tasks.faults import BY_NAME, MAX_BELT, SIZE, Changes, Obstacle, Situation
from tasks.lands import Cut, Land, load, maps_for

# Under the drill of a chain that works. An episode mines less than 100.
LEAST_ORE = 150
SHAPES = 40  # tried on a map before another map gets its turn

# Why a map or a place was passed over, for whoever wants to know (measuring).
Tally = Counter


def possible(fault: str, product: str) -> bool:
    """Can a chain for this product have both faults, each in its own part?"""
    names = set(fault.split("+"))
    if len(names & {"inserter_turned", "no_inserter", "inserter_moved"}) == 2:
        return product in chains.SMELTED  # the others have one inserter
    # Where coal is the product, only the drill can run out of it.
    return not (product == "coal" and "coal_gone" in names and names & {"drill_turned", "ore_gone"})


def generate(rng: random.Random, seed: int, fault: str, product: str, tally: Tally | None = None) -> Situation:
    tally = Counter() if tally is None else tally
    maps, ore = maps_for(seed), chains.ORES[product]
    for _ in range(1000):
        land = load(rng.choice(maps))
        tally["maps tried"] += 1
        drills = land.drills(ore, LEAST_ORE)
        if not len(drills):
            tally[f"map without a place for a drill on {ore}"] += 1
            continue
        for _ in range(SHAPES):
            found = _place(rng, land, drills, fault, product, tally)
            if found:
                chain, changes, cut = found
                drill = chain[0]
                under = land.amount[cut.y + drill.y:cut.y + drill.y + 2, cut.x + drill.x:cut.x + drill.x + 2]
                warm = rng.choice([0, 1800, 3600, 5400])
                return Situation(seed, fault, product, chain, (Ore(ore, drill.x, drill.y, 2, 2, int(under.max())),), changes,
                                 (), 0 if changes.cold else warm, cut)
        tally["map without this fault"] += 1
    raise RuntimeError(f"no real terrain for {fault} with {product}")


def _place(rng: random.Random, land: Land, drills: np.ndarray, fault: str, product: str, tally: Tally):
    """A random shape on a random place where it fits, or None."""
    names = fault.split("+")
    tree, made = "tree_in_way" in names, [n for n in names if n != "tree_in_way"]
    chain = faults.random_chain(rng, product, (3 if tree else 0, MAX_BELT))
    corner = drills - (chain[0].x, chain[0].y)  # the top-left of the field
    fits = ((corner >= LAY_MARGIN) & (corner + SIZE + LAY_MARGIN <= land.ground.shape[0])).all(axis=1)
    tally["places"] += len(corner)
    tally["place: field over the edge of the map"] += int((~fits).sum())
    corner = corner[fits]
    belts = [p for p in chain if p.name == "transport-belt"]
    others = [t for p in chain if p not in belts for t in p.tiles()]
    free = ~_at(land.blocked, corner, others).any(axis=1)
    on_belt = _at(land.ground, corner, [(p.x, p.y) for p in belts])
    good = free & ~(on_belt == "~").any(axis=1)
    tally["place: water under the chain"] += int((~good).sum())
    if tree:
        good &= (on_belt[:, 1:-1] == "T").any(axis=1)
    places = np.nonzero(good)[0]
    if not len(places):
        return None
    for i in rng.sample(range(len(places)), min(len(places), 25 if tree else 1)):
        place = places[i]
        cut = Cut(land.number, int(corner[place][0]), int(corner[place][1]), SIZE)
        found = [_tree(rng, belts, on_belt[place], cut)] if tree else []
        for name in made:
            if None in found:
                break
            found.append(_made(rng, chain, name, product, cut, tally))
        if None in found:
            continue
        changes = _together([c for c, _ in found])
        # Only ore_gone changes the piece of the map, and then the drill must move.
        laid = next((c for _, c in found if c.spent), cut)
        if changes and not (laid.spent and (chain[0].x, chain[0].y) in changes.remove):
            return chain, changes, laid
        tally["both faults in the same part"] += 1
    return None


def _together(found: list[Changes]) -> Changes | None:
    """One set of changes, or None when they get in each other's way: a part that
    is wrong twice needs only one repair."""
    if len(found) == 1:
        return found[0]
    a, b = found
    if set(a.remove) & set(b.remove):
        return None
    built = [{t for p in c.build for t in p.tiles()} for c in found]
    if built[0] & built[1] or (built[0] | built[1]) & {*a.keep_free, *b.keep_free}:
        return None
    if (built[0] & set(b.remove)) | (built[1] & set(a.remove)):
        return None  # what one puts there, the other would take away
    return Changes(a.remove + b.remove, a.obstacles + b.obstacles, a.build + b.build,
                   a.fill_chest or b.fill_chest, cold=a.cold or b.cold)


def _at(grid: np.ndarray, corner: np.ndarray, tiles: list[Tile]) -> np.ndarray:
    """What lies on each of these tiles, for each place of the field."""
    if not tiles:
        return np.zeros((len(corner), 0), grid.dtype)
    x, y = np.array(tiles).T
    return grid[corner[:, 1:] + y, corner[:, :1] + x]


def _made(rng, chain, fault: str, product: str, cut: Cut, tally: Tally):
    """A fault that somebody made, as on the grass field."""
    drill, ore = chain[0], chains.ORES[product]
    if fault == "ore_gone":
        spent = {t: rng.randint(1, 2) for t in drill.tiles()}
        cut = replace(cut, spent=tuple(spent.items()))
        if not _ore_elsewhere(cut, chain, ore):
            tally["no other ore in the field"] += 1
            return None
        return Changes(), cut
    changes = BY_NAME[fault](rng, chain, (Ore(ore, drill.x, drill.y, 2, 2),))
    if changes is None:
        return None
    needed = [t for p in changes.build for t in p.tiles()] + list(changes.keep_free)
    if any(cut.blocked[y, x] for x, y in needed):
        tally[f"{fault}: water where the fault or the repair must be"] += 1
        return None
    return replace(changes, crowd=()), cut


def _ore_elsewhere(cut: Cut, chain: tuple[Part, ...], ore: str) -> bool:
    """Is there a place for the drill, with enough ore and next to nothing else?"""
    taken = {t for p in chain[1:] for t in p.tiles()} | set(chain[0].tiles())
    x, y = (load(cut.number).drills(ore, LEAST_ORE) - (cut.x, cut.y)).T
    inside = (x >= 0) & (y >= 0) & (x + 2 <= SIZE) & (y + 2 <= SIZE)
    return any(taken.isdisjoint((i + dx, j + dy) for dx in (0, 1) for dy in (0, 1)) for i, j in zip(x[inside], y[inside]))


def _tree(rng, belts: list[Part], ground: np.ndarray, cut: Cut):
    """The fault is a tree that was already in the way: the chain stops before it
    and goes on behind it. None when that is not in a straight piece of belt."""
    i = rng.choice([i for i in range(1, len(belts) - 1) if ground[i] == "T"])
    if len({b.direction for b in belts[i - 1:i + 2]}) > 1:
        return None
    tile = belts[i].x, belts[i].y
    return Changes(remove=(tile,), obstacles=(Obstacle("tree", *tile),), cold=True), cut
