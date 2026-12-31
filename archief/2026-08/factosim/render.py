"""ASCII-render. Puur debug: buiten de trainingsloop houden."""

from .sim import (EMPTY, DRILL, BELT, INSERTER, FURNACE, ASSEMBLER, CHEST,
                  ENT_CHAR, BELT_CHAR, INSERTER_CHAR, ITEM_CHAR, NO_ITEM)


def render(sim, env=0, show_items=True):
    lines = []
    for y in range(sim.H):
        row = []
        for x in range(sim.W):
            e = sim.ent[env, y, x]
            d = sim.dirn[env, y, x]
            if e == BELT:
                c = BELT_CHAR[d]
                if show_items and sim.item[env, y, x] != NO_ITEM:
                    c = ITEM_CHAR[int(sim.item[env, y, x])]
            elif e == INSERTER:
                c = INSERTER_CHAR[d]
            elif e == EMPTY:
                c = ":" if sim.ore[env, y, x] else "."
            else:
                c = ENT_CHAR[int(e)]
            row.append(c)
        lines.append(" ".join(row))
    chest = {k: int(v) for k, v in enumerate(sim.chest[env]) if v}
    lines.append(f"tick={sim.tick}  chest={chest}")
    return "\n".join(lines)


def legend():
    return (": erts   D drill   b/^>v< belt   \u2192 inserter   "
            "F furnace   A assembler   C chest   o/p/g items")
