"""
scripts/architect/block_variants.py -- alle tier-combinaties van het
green-circuit blok naast elkaar.

Drie vragen tegelijk:
  1. wat kost elke variant aan erts om te bouwen
  2. hoeveel ruimte kost hij
  3. hoeveel belts heeft hij nodig

De sleutel zit in de ratio. Een cable-assembler moet 3 cable per circuit
leveren; is zijn doorvoer precies 3x die van de circuit-assembler ernaast,
dan kun je ze 1-op-1 aan elkaar koppelen met een inserter ertussen en
verdwijnt de interne cable-belt volledig. Dat is geen ontwerpkeuze maar een
eigenschap van de crafting speeds, en hij komt er maar bij een paar
combinaties precies uit.

Draaien:
    python scripts/architect/block_variants.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from architect import logistics as log
from architect import tree

TIERS = ["assembling-machine-1", "assembling-machine-2", "assembling-machine-3"]
KORT = {"assembling-machine-1": "AM1", "assembling-machine-2": "AM2",
        "assembling-machine-3": "AM3"}


def variant(boek, cable_tier: str, circuit_tier: str, rate: float,
            direct: bool) -> dict:
    """Eén combinatie doorgerekend.

    `direct` koppelt elke cable-assembler aan precies een circuit-assembler.
    Dat schrapt de interne belt, maar de traagste van de twee bepaalt dan het
    tempo van het paar -- vandaar de min() hieronder.
    """
    mc = boek.machines[cable_tier]
    mg = boek.machines[circuit_tier]
    r_circuit = boek.recipes["electronic-circuit"]
    r_cable = boek.recipes["copper-cable"]

    per_circuit = mg.crafts_per_second(r_circuit)
    per_cable = mc.crafts_per_second(r_cable) * r_cable.outputs["copper-cable"]
    ratio = per_cable / (per_circuit * 3)          # 1,0 = precies genoeg

    n_circuit = math.ceil(rate / per_circuit - 1e-9)
    n_cable = math.ceil(rate * 3 / per_cable - 1e-9)
    if direct == "paar":
        # 1-op-1 koppelen: de traagste helft bepaalt het tempo van het paar.
        # Dat is een beperking van de LAYOUT, niet van het spel -- zie "groep".
        per_paar = min(per_circuit, per_cable / 3)
        n_circuit = n_cable = math.ceil(rate / per_paar - 1e-9)

    breedte = max(n_cable * mc.size[1], n_circuit * mg.size[1])

    # --- inserters -------------------------------------------------------
    ins: dict[str, int] = {}

    def bij(naam, aantal):
        ins[naam] = ins.get(naam, 0) + aantal

    bij(log.kies_inserter(boek, per_cable / 2).naam, n_cable)          # copper in
    if direct:
        # machine naar machine: aangrenzend, dus geen long-handed mogelijk.
        # Bij groepskoppeling draagt elke cable-assembler zijn eigen output
        # weg, ongeacht hoeveel circuit-assemblers eraan hangen.
        d = log.kies_inserter(boek, per_cable, afstand=1)
        bij(d.naam, n_cable * d.aantal)                               # cable direct
    else:
        bij(log.kies_inserter(boek, per_cable).naam, n_cable)         # cable -> belt
        d = log.kies_inserter(boek, per_circuit * 3)
        bij(d.naam, n_circuit * d.aantal)                             # belt -> circuit
    bij(log.kies_inserter(boek, per_circuit).naam, n_circuit)         # iron in
    # circuits moeten over de ijzerbelt heen: dat kan alleen long-handed
    bij(log.kies_inserter(boek, per_circuit, afstand=2).naam, n_circuit)

    # --- belts -----------------------------------------------------------
    # Een belt heeft twee lanes en die zijn los te gebruiken: iron erin op de
    # ene, circuits eruit op de andere. Dat is een belt-LIJN minder zonder een
    # item minder -- de reden dat het referentieontwerp met twee lijnen toe kan.
    lijnen = [("copper-plate", rate * 1.5), ("iron+circuits", max(rate, rate))]
    if not direct:
        lijnen.insert(1, ("copper-cable", rate * 3))
    belts: dict[str, int] = {}
    for _, per_s in lijnen:
        keuze = log.kies_belt(boek, per_s * 2 if "+" in _ else per_s)
        belts[keuze.naam] = belts.get(keuze.naam, 0) + breedte * keuze.aantal

    # --- bouwkosten ------------------------------------------------------
    order = {cable_tier: n_cable, circuit_tier: n_circuit, **ins, **belts}
    if cable_tier == circuit_tier:
        order = {cable_tier: n_cable + n_circuit, **ins, **belts}
    kosten = tree.bill_of_materials(boek, order, {"heavy-oil": "advanced-oil-processing"})

    return {
        "cable": cable_tier, "circuit": circuit_tier, "direct": direct,
        "ratio": ratio, "n_cable": n_cable, "n_circuit": n_circuit,
        "n_machines": n_cable + n_circuit,
        "kw": n_cable * mc.kw + n_circuit * mg.kw,
        "breedte": breedte,
        "tegels": breedte * (13 if not direct else 10),
        "n_belts": len(lijnen), "belt_stukken": sum(belts.values()),
        "n_inserters": sum(ins.values()), "inserters": ins,
        "iron": kosten.get("iron-ore", 0), "copper": kosten.get("copper-ore", 0),
        "crude": kosten.get("crude-oil", 0), "coal": kosten.get("coal", 0),
    }


def main() -> None:
    boek = tree.load()
    ROUTES = {"heavy-oil": "advanced-oil-processing",
              "light-oil": "heavy-oil-cracking",
              "petroleum-gas": "light-oil-cracking",
              "solid-fuel": "solid-fuel-from-light-oil"}
    sol = tree.solve(boek, {"rocket-part": 100 / 3600}, ROUTES)
    rate = sol.rates["electronic-circuit"]

    print(f"Green circuits: {rate:.4f}/s (1 raket/uur) | Factorio {boek.version}\n")

    rijen = []
    for c in TIERS:
        for g in TIERS:
            for direct in (False, "paar", "groep"):
                rijen.append(variant(boek, c, g, rate, direct))

    print(f"{'cable':>5} {'circ':>5} {'koppeling':<12}{'ratio':>7}{'mach':>6}"
          f"{'belts':>7}{'ins':>5}{'kW':>7}{'tegels':>8}"
          f"{'iron-ore':>10}{'copper-ore':>12}")
    print("-" * 92)
    for r in sorted(rijen, key=lambda r: r["iron"] + r["copper"]):
        markering = ("  <-- 1:1 exact" if r["direct"] == "paar"
                     and abs(r["ratio"] - 1) < 1e-9 else "")
        print(f"{KORT[r['cable']]:>5} {KORT[r['circuit']]:>5} "
              f"{r['direct'] or 'via belt':<12}"
              f"{r['ratio']:>7.2f}{r['n_machines']:>6}{r['n_belts']:>7}"
              f"{r['n_inserters']:>5}{r['kw']:>7.0f}{r['tegels']:>8}"
              f"{r['iron']:>10,.0f}{r['copper']:>12,.0f}{markering}")

    # --- de terugverdienvraag -------------------------------------------
    print()
    goedkoopst = min(rijen, key=lambda r: r["iron"] + r["copper"])
    duurst = max(rijen, key=lambda r: r["iron"] + r["copper"])
    erts_per_s = rate * 1.5 + rate           # copper + iron die er doorheen gaat
    for naam, r in (("goedkoopst", goedkoopst), ("duurst", duurst)):
        totaal = r["iron"] + r["copper"]
        print(f"{naam:>11}: {KORT[r['cable']]}+{KORT[r['circuit']]} "
              f"{r['direct'] or 'via belt':<9} "
              f"{totaal:>8,.0f} erts = {totaal / erts_per_s / 60:5.1f} minuten "
              f"van wat dit blok zelf verbruikt")


if __name__ == "__main__":
    main()
