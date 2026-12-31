"""
scripts/architect/blocks.py -- elk blok van het raketpad, met dezelfde regels.

Geen enkele regel hierin weet iets van green circuits. Wat de green-circuit-
oefening opleverde staat in architect/block.py als drie regels, en dit script
laat ze los op alle negentien bloktypes.

Draaien:
    python scripts/architect/blocks.py                 # 1 raket/uur
    python scripts/architect/blocks.py --blok advanced-circuit
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from architect import block, tree

ROUTES = {"heavy-oil": "advanced-oil-processing",
          "light-oil": "heavy-oil-cracking",
          "petroleum-gas": "light-oil-cracking",
          "solid-fuel": "solid-fuel-from-light-oil"}


def toon(p: block.BlockPlan, boek) -> None:
    print(f"\n{p.product}  --  {p.rate:.4g}/s")
    print("-" * 74)
    for naam, aantal in p.machines.items():
        rol = "hoofd" if naam == p.main else f"intern, {p.ratios.get(naam, '?')}"
        print(f"  {aantal:>3} x {p.machine_type[naam]:<22} {naam:<26} {rol}")
    print(f"  {'':>3}   {'':<22} {p.tegels} tegels, {p.kw / 1000:.2f} MW")
    print("  poorten:")
    for q in p.inputs:
        print(f"    in   {q.item:<24}{q.rate:>8.3g}/s  {'pipe' if q.fluid else 'belt'}")
    for q in p.outputs:
        print(f"    uit  {q.item:<24}{q.rate:>8.3g}/s  {'pipe' if q.fluid else 'belt'}")
    if p.lijnen:
        print("  beltlijnen: " + " | ".join(p.lijnen))
    if p.pipes:
        print("  pipes:      " + " | ".join(p.pipes))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minuten", type=float, default=60.0)
    ap.add_argument("--blok", default=None, help="alleen dit product uitschrijven")
    args = ap.parse_args()

    boek = tree.load()
    sol = tree.solve(boek, {"rocket-part": 100 / (args.minuten * 60)}, ROUTES)

    plannen = {}
    for naam, crafts in sol.rates.items():
        r = boek.recipes[naam]
        product = next(iter(r.outputs))
        plannen[product] = block.plan(
            boek, product, crafts * r.outputs[product], routes=ROUTES)

    # Een item dat AL zijn afnemers zelf maken, hoeft geen eigen blok meer.
    # Zonder deze stap tel je die machines twee keer: een keer in het centrale
    # blok en een keer binnen elke afnemer.
    afnemers: dict[str, set[str]] = {}
    intern_bij: dict[str, set[str]] = {}
    for product, p in plannen.items():
        for q in p.inputs:
            afnemers.setdefault(q.item, set()).add(product)
        for item in p.internal:
            intern_bij.setdefault(item, set()).add(product)
    vervallen = {i for i, waar in intern_bij.items()
                 if afnemers.get(i, set()) <= waar}

    if args.blok:
        toon(plannen[args.blok], boek)
        return

    print(f"Alle blokken voor 1 raket per {args.minuten:g} minuten | "
          f"Factorio {boek.version}\n")
    print(f"{'blok':<24}{'mach':>5}{'tegels':>8}{'MW':>7}{'lijnen':>8}{'pipes':>7}"
          f"  intern (ratio)")
    print("-" * 92)
    levend = {k: v for k, v in plannen.items() if k not in vervallen}
    for product, p in sorted(levend.items(), key=lambda kv: -kv[1].n_machines):
        intern = ", ".join(f"{n.split('-')[0]} {p.ratios.get(n, '')}"
                           for n in p.internal.values()) or "-"
        print(f"{product:<24}{p.n_machines:>5}{p.tegels:>8}{p.kw / 1000:>7.2f}"
              f"{len(p.lijnen):>8}{len(p.pipes):>7}  {intern}")
    for product in sorted(vervallen):
        p = plannen[product]
        print(f"{product:<24}{'--':>5}{'':>8}{'':>7}{'':>8}{'':>7}  "
              f"vervalt: elke afnemer maakt het zelf")

    tot_m = sum(p.n_machines for p in levend.values())
    tot_t = sum(p.tegels for p in levend.values())
    print("-" * 92)
    print(f"{'totaal':<24}{tot_m:>5}{tot_t:>8}"
          f"{sum(p.kw for p in levend.values()) / 1000:>7.2f}")

    controle = sum(m.count for m in tree.machines_needed(sol))
    vlag = "klopt" if tot_m == controle else f"WIJKT AF van {controle}"
    print(f"\nControle tegen de rate-solver: {controle} machines -- {vlag}")

    print("\nWaar de expansieregel toeslaat:")
    for product, p in sorted(plannen.items()):
        for item, recept in p.internal.items():
            e = block.expansion(boek, boek.recipes[recept])
            hoe = "oneindig (geen vaste invoer)" if e == float("inf") else f"{e:.2f}"
            print(f"  {product:<24} haalt {item:<16} naar binnen (expansie {hoe})")


if __name__ == "__main__":
    main()
