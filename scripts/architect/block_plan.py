"""
scripts/architect/block_plan.py -- het green-circuit blok doorgerekend.

Eerste blok uit de ladder: copper plate en iron plate erin, green circuits
eruit, met de copper cable binnen het blok gemaakt. Dat laatste is geen
detail maar de kern -- cable heeft 1,5x het volume van de plates waaruit hij
komt, dus hem van buiten aanvoeren kost meer belt dan hem hier maken.

Draaien:
    python scripts/architect/block_plan.py                 # 1 raket/uur
    python scripts/architect/block_plan.py --rate 10.833   # direct een rate
"""

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from architect import logistics as log
from architect import tree

TIERS = ["assembling-machine-1", "assembling-machine-2", "assembling-machine-3"]


def plan(boek, tier_naam: str, circuits_per_s: float) -> dict:
    """Alles wat uit de gevraagde rate volgt, voor een gekozen assembler-tier."""
    m = boek.machines[tier_naam]
    r_circuit = boek.recipes["electronic-circuit"]
    r_cable = boek.recipes["copper-cable"]

    # 1 green circuit = 1 iron plate + 3 copper cable; 1 copper plate = 2 cable
    cable_per_s = circuits_per_s * r_circuit.inputs["copper-cable"]
    iron_per_s = circuits_per_s * r_circuit.inputs["iron-plate"]
    copper_per_s = cable_per_s / r_cable.outputs["copper-cable"]

    per_circuit_machine = m.crafts_per_second(r_circuit)          # circuits/s
    per_cable_machine = m.crafts_per_second(r_cable) * r_cable.outputs["copper-cable"]

    n_circuit = math.ceil(circuits_per_s / per_circuit_machine - 1e-9)
    n_cable = math.ceil(cable_per_s / per_cable_machine - 1e-9)

    return {
        "tier": tier_naam,
        "speed": m.speed,
        "n_circuit": n_circuit,
        "n_cable": n_cable,
        "n_totaal": n_circuit + n_cable,
        "kw": (n_circuit + n_cable) * m.kw,
        "tegels": (n_circuit + n_cable) * m.size[0] * m.size[1],
        "stromen": {
            "copper-plate in": copper_per_s,
            "iron-plate in": iron_per_s,
            "copper-cable intern": cable_per_s,
            "green-circuit uit": circuits_per_s,
        },
        # per machine: wat één inserter moet bijhouden
        "poorten": {
            "cable-asm: copper in": per_cable_machine / r_cable.outputs["copper-cable"],
            "cable-asm: cable uit": per_cable_machine,
            "circuit-asm: iron in": per_circuit_machine,
            "circuit-asm: cable in": per_circuit_machine * 3,
            "circuit-asm: circuits uit": per_circuit_machine,
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=None,
                    help="green circuits/s (default: wat 1 raket/uur vraagt)")
    args = ap.parse_args()

    boek = tree.load()
    if args.rate is None:
        ROUTES = {"heavy-oil": "advanced-oil-processing",
                  "light-oil": "heavy-oil-cracking",
                  "petroleum-gas": "light-oil-cracking",
                  "solid-fuel": "solid-fuel-from-light-oil"}
        sol = tree.solve(boek, {"rocket-part": 100 / 3600}, ROUTES)
        rate = sol.rates["electronic-circuit"]
        print(f"Uit het raketplan (1 raket/uur): {rate:.4f} green circuits/s")
    else:
        rate = args.rate
        print(f"Gevraagd: {rate:.4f} green circuits/s")

    print(f"Data: Factorio {boek.version} | geen modules, geen beacons\n")

    print(f"{'tier':<22}{'speed':>7}{'circuit':>9}{'cable':>7}{'totaal':>8}"
          f"{'kW':>8}{'tegels':>8}")
    plannen = {}
    for t in TIERS:
        p = plan(boek, t, rate)
        plannen[t] = p
        print(f"{t:<22}{p['speed']:>7.2f}{p['n_circuit']:>9}{p['n_cable']:>7}"
              f"{p['n_totaal']:>8}{p['kw']:>8.0f}{p['tegels']:>8}")

    beste = plannen["assembling-machine-3"]
    print(f"\nSTROMEN (gelijk voor elke tier)")
    for naam, v in beste["stromen"].items():
        belt = log.kies_belt(boek, v)
        print(f"  {naam:<24}{v:>8.2f} /s   -> {belt}")

    print(f"\nINSERTERS per machinepoort ({beste['tier']})")
    for naam, v in beste["poorten"].items():
        ins = log.kies_inserter(boek, v)
        print(f"  {naam:<28}{v:>7.2f} /s   -> {ins}")

    print(f"\nTOTAAL INSERTERS")
    n = (beste["n_cable"] * 2 + beste["n_circuit"] * 3)
    print(f"  {beste['n_cable']}x2 op de cable-assemblers + "
          f"{beste['n_circuit']}x3 op de circuit-assemblers = {n} stuks")


if __name__ == "__main__":
    main()
