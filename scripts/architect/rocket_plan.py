"""
scripts/rocket_plan.py -- wat kost een raket per X minuten?

Rekent het hele raketpad terug van rocket-part naar erts en toont per recept
de rate, het aantal machines, en onderaan de grondstofvraag per seconde.

Twee delen die niet door elkaar mogen lopen:
  FLOW      de fabriek die draait -- machines en erts per seconde
  VOORRAAD  de fabriek eenmalig bouwen -- daar zit de silo, en daar komt
            steen binnen (concrete) en heavy oil (lubricant)

Draaien:
    python scripts/architect/rocket_plan.py              # 1 raket per uur
    python scripts/architect/rocket_plan.py --minuten 5  # megabase
    python scripts/architect/rocket_plan.py --tier start # AM1 + stone furnace
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from architect import power, tree

# De vier keuzepunten uit de olie-tak. Elke andere combinatie is een ander
# antwoord; deze is de cascade die niets laat ophopen (zie --routes).
ROUTES = {
    "heavy-oil": "advanced-oil-processing",
    "light-oil": "heavy-oil-cracking",
    "petroleum-gas": "light-oil-cracking",
    "solid-fuel": "solid-fuel-from-light-oil",
}

PARTS_PER_RAKET = 100          # rocket_parts_required in de silo-prototype


def streep(titel: str) -> None:
    print(f"\n{titel}\n" + "-" * 74)


def toon_machines(rijen, kop: str) -> None:
    streep(kop)
    print(f"{'wat':<26}{'machine':<24}{'nodig':>8}{'bezetting':>11}")
    for r in rijen:
        print(f"{r.recipe:<26}{r.machine:<24}{r.count:>8}{r.utilisatie:>10.0%}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minuten", type=float, default=60.0,
                    help="minuten per raket (default 60)")
    ap.add_argument("--tier", choices=["eindspel", "start"], default="eindspel")
    ap.add_argument("--mining-prod", type=float, default=0.0,
                    help="mining productivity als fractie (1.0 = +100%%, level 10)")
    args = ap.parse_args()

    boek = tree.load()
    tier = tree.TIER_EINDSPEL if args.tier == "eindspel" else tree.TIER_START
    per_sec = PARTS_PER_RAKET / (args.minuten * 60)

    print(f"DOEL: 1 raket per {args.minuten:g} minuten "
          f"= {PARTS_PER_RAKET} rocket-parts / {args.minuten * 60:g}s "
          f"= {per_sec:.4f} parts/s")
    print(f"Data: Factorio {boek.version} | tier: {args.tier} | "
          f"geen modules, geen beacons | "
          f"mining productivity +{args.mining_prod:.0%}")

    sol = tree.solve(boek, {"rocket-part": per_sec}, ROUTES)

    # ---------------------------------------------------------------- flow
    streep("PRODUCTIE -- wat er per seconde moet draaien")
    print(f"{'recept':<26}{'crafts/s':>10}{'  ->  items/s':<20}")
    for naam, rate in sorted(sol.rates.items(), key=lambda kv: -kv[1]):
        r = boek.recipes[naam]
        uit = " + ".join(f"{v * rate:.3g} {k}" for k, v in r.outputs.items())
        print(f"{naam:<26}{rate:>10.4f}  ->  {uit}")

    machines = tree.machines_needed(sol, tier)
    toon_machines(machines, "FABRIEKEN -- hoeveel van elk")
    totaal = sum(m.count for m in machines)
    print(f"{'':<26}{'totaal':<24}{totaal:>8}")

    drills = tree.miners_needed(sol, args.mining_prod)
    toon_machines(drills, "WINNING -- drills, pumpjacks, pompen")

    streep("GRONDSTOFFEN -- wat de fabriek per seconde opeet")
    for item, v in sol.raw.items():
        print(f"  {item:<16}{v:>12.2f} /s{v * 60:>14.0f} /min")

    streep("STROOM -- en wat je daarvoor moet neerzetten")
    mw = (sum(m.kw for m in machines) + sum(m.kw for m in drills)) / 1000
    print(f"  vraag van de machines hierboven: {mw:.1f} MW")
    print(f"  een steam turbine levert {power.turbine_mw(boek):.2f} MW"
          f" -- dat is de bottleneck, niet de reactor")
    print()
    print(f"  kern   {power.nuclear_plan(boek, mw)}")
    print(f"  zon    {power.solar_plan(boek, mw)}")

    # Waar gaat het erts heen? Elk onderdeel apart doorgerekend op zijn eigen
    # rate. De som wijkt af van het totaal waar ketens elkaar overlappen.
    streep("HERKOMST -- welk onderdeel trekt welk erts")
    print(f"{'onderdeel':<24}{'per/s':>8}{'iron-ore/s':>13}{'copper-ore/s':>14}")
    onderdelen = [("rocket-control-unit", 10), ("low-density-structure", 10),
                  ("rocket-fuel", 10), ("  waarvan speed-module", 10),
                  ("  waarvan processing-unit", 10)]
    # Los bekeken houdt de rocket-fuel-tak petroleum gas over; in de volle
    # keten eten plastic en sulfur dat op. Vandaar surplus="auto" hier, en
    # alleen hier -- deze kolommen zijn indicatief, het totaal hierboven is exact.
    for label, per_part in onderdelen:
        item = label.replace("  waarvan ", "")
        deel = tree.solve(boek, {item: per_sec * per_part}, ROUTES, surplus="auto")
        print(f"{label:<24}{per_sec * per_part:>8.2f}"
              f"{deel.raw.get('iron-ore', 0):>13.1f}"
              f"{deel.raw.get('copper-ore', 0):>14.1f}")

    # ------------------------------------------------------------ voorraad
    streep("DE FABRIEK BOUWEN -- eenmalig, geen doorstroming")
    bouw: dict[str, float] = {}
    for m in machines + drills:
        if m.machine in boek.recipes:      # de silo zit al in `machines`
            bouw[m.machine] = bouw.get(m.machine, 0) + m.count
    lijst = tree.bill_of_materials(boek, bouw, ROUTES)
    print("  gevraagd: " + ", ".join(f"{int(v)}x {k}" for k, v in sorted(bouw.items())))
    print()
    for item, v in lijst.items():
        print(f"  {item:<16}{v:>14,.0f}")


if __name__ == "__main__":
    main()
