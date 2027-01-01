"""The exam: products no network was trained on, from the episodes of
learn.evaluate --product.

    python -m learn.exam runs/l1/steel.jsonl runs/l1/bricks.jsonl

Every product has a result of its own: bricks look much like plates, steel does
not. Per product the faults are in groups, because only near the furnaces steel is
something new. There is no pass mark: it shows what a network understood.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from learn.report import Result
from tasks.faults import RIGHT_AS_IS, Situation, generate

AWAY, AT, UNTOUCHED = "away from furnaces", "at the furnaces", "no fault"
HIDDEN = "  of which hidden"  # part of AT, shown on its own as well


def near_furnace(s: Situation) -> bool:
    """Is what is broken a furnace, or an inserter that fills or empties one? A
    belt or drill that is wrong is not, also when a furnace comes right after it."""
    broken = [i for i, p in enumerate(s.chain) if (p.x, p.y) in s.changes.remove]

    def is_furnace(i: int) -> bool:
        return 0 <= i < len(s.chain) and s.chain[i].name == "stone-furnace"
    return any(is_furnace(i) or s.chain[i].name == "burner-inserter" and (is_furnace(i - 1) or is_furnace(i + 1))
               for i in broken)


def is_hidden(s: Situation) -> bool:
    """Steel comes so slowly that the last inserter has nothing to take when it
    runs out of coal. The game then says "waiting for items", not "no fuel" (F76)."""
    last = s.chain[-2]
    return s.fault == "coal_gone" and s.product == "steel-plate" and s.changes.remove == ((last.x, last.y),)


def groups(s: Situation) -> list[str]:
    if s.fault in RIGHT_AS_IS:
        return [UNTOUCHED]
    if not near_furnace(s):
        return [AWAY]
    return [AT, HIDDEN] if is_hidden(s) else [AT]


def report(episodes: list[dict]) -> str:
    """One product after the other, never added up."""
    per_product = defaultdict(list)
    for e in episodes:
        if not e["product"]:
            raise ValueError("these episodes are not from the exam; see learn.report")
        per_product[e["product"]].append(e)
    parts = []
    for product, played in per_product.items():
        result = Result(played)
        rows = defaultdict(list)
        for e in played:
            for group in groups(generate(e["seed"], e["fault"], e["step"], product)):
                rows[group].append(e)
        parts += [f"=== {product} ===", result.rows({g: rows[g] for g in (AWAY, AT, HIDDEN, UNTOUCHED) if rows[g]}), "",
                  result.table(total=False), ""]
    return "\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("episodes", type=Path, nargs="+")
    args = parser.parse_args()
    print(report([json.loads(line) for path in args.episodes for line in path.read_text(encoding="utf-8").splitlines()]))


if __name__ == "__main__":
    main()
