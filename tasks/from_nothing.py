"""The situations of learning task 2, "build from nothing" (docs/leertaken/L2-bouw-vanaf-nul.md).

Every one starts as a chain that could work, from the dice and rules of L1, and
then most of it is taken away. So there is always a solution, and the field, the
products and the obstacles are those the network knows. Steps 1 to 4 of L2 are
steps 6 to 9 here, see faults.L2:

    6  two or three parts next to each other are missing
    7  only the drill and the chest are left
    8  only the chest is left, and the ore
    9  the same, with an obstacle of L1 in the way the chain would take

Step 8 has the same fields as `no_fault` in step 1 of L1, seed by seed: those are
also the fields that Koen built on himself (F92). Step 7 as well, except where the
drill stood right at the chest: then nothing would be missing.
"""

from __future__ import annotations

import random
from dataclasses import replace

from game import chains
from game.chains import Part
from tasks import faults
from tasks.faults import ASSEMBLERS, FROM_NOTHING, MAX_ACTIONS, Changes, Situation
from tasks.parts import BURNS, UNDERGROUND_REACH

GONE = {"two_gone": 2, "three_gone": 3}
# Actions that must be left over after building the chain as it was drawn: a player
# may make a few mistakes. Without an obstacle it never takes more than 20.
SPARE = 6


def generate(seed: int, fault: str | None, step: int, product: str | None) -> Situation:
    """See faults.generate, which comes here for these steps."""
    rng = random.Random(f"from nothing {seed}")  # apart from the dice of L1
    allowed = list(FROM_NOTHING[step])
    chosen = rng.choice(allowed)  # also when it is given: the other dice stay the same
    fault = fault or chosen
    if fault not in allowed:
        raise ValueError(f"no fault {fault!r} in step {step}")
    if fault in ("only_drill", "only_chest"):
        whole = faults.generate(seed, "no_fault", 1, product)
        while fault == "only_drill" and len(whole.chain) == 2:
            whole = faults.on_grass(rng, seed, "no_fault", 1, whole.product)
        return _emptied(whole, fault, whole.chain[:1] if fault == "only_drill" else ())
    drawn = rng.choice(list(chains.PRODUCTS))
    product = product or drawn
    if product not in chains.ORES:
        raise ValueError(f"no product {product!r}")
    if fault in GONE:
        return _parts_gone(rng, seed, fault, product)
    obstacle = fault.removeprefix("only_chest+")
    while True:
        whole = faults.on_grass(rng, seed, obstacle, 5 if obstacle in ASSEMBLERS else 2, product)
        if actions_to_build(whole) <= MAX_ACTIONS - SPARE:
            return _emptied(whole, fault, ())


def _emptied(whole: Situation, fault: str, stays: tuple[Part, ...]) -> Situation:
    """Only these parts and the chest stay. Nothing ever worked here, so the chest
    is empty and nothing lies on the ground."""
    gone = tuple((p.x, p.y) for p in whole.chain[:-1] if p not in stays)
    return replace(whole, fault=fault, changes=replace(whole.changes, remove=gone, cold=True), warm_ticks=0)


def _parts_gone(rng: random.Random, seed: int, fault: str, product: str) -> Situation:
    """This many next to each other, from drill to chest. Never belts only: that is
    `belt_gap` of L1. And something besides the chest stays, or it would be step 8."""
    many = GONE[fault]
    while True:
        whole = faults.on_grass(rng, seed, "no_fault", 1, product)
        parts = whole.chain[:-1]
        options = [gone for i in range(len(parts) - many + 1) if len(gone := parts[i:i + many]) < len(parts)
                   and any(p.name != "transport-belt" for p in gone)]
        if options:
            gone = rng.choice(options)
            return replace(whole, fault=fault, changes=Changes(remove=tuple((p.x, p.y) for p in gone)))


def actions_to_build(whole: Situation) -> int:
    """What it takes to build this chain on the empty field the way it was drawn,
    past its obstacle. The best way can be shorter, and is never longer."""
    covered, obstacles = whole.changes.remove, whole.changes.obstacles
    parts = [p for p in whole.chain[:-1] if (p.x, p.y) not in covered]
    fuelled = [p for p in parts if p.name in BURNS and not (p.name == "burner-inserter" and whole.product == "coal")]
    if any(o.kind == "tree" for o in obstacles):
        past = 2  # cut it down, and a belt
    elif len(covered) < UNDERGROUND_REACH:
        past = 0  # both ends of an underground belt take the place of the belts beside it
    else:
        past = len(whole.changes.keep_free)
    return len(parts) + len(fuelled) + past
