"""De drie basisketens, vergeleken met wat de spelcijfers voorspellen."""

import pytest

from game import ketens
from game.wereld import Erts

IJZER = [Erts("iron-ore", 2, 3, 6, 4)]
MINUUT = 3600


@pytest.mark.parametrize("keten, item, minstens, hoogstens", [
    # Burner drill: 0,25 erts per seconde, dus 15 per minuut.
    (ketens.drill_kist, "iron-ore", 14, 15),
    # Belt, inserter en furnace houden aan het begin een paar stuks onderweg.
    (ketens.drill_belt_kist, "iron-ore", 12, 14),
    (ketens.drill_furnace_kist, "iron-plate", 12, 14),
])
def test_keten_levert_wat_het_spel_voorspelt(w, keten, item, minstens, hoogstens):
    w.reset(IJZER)
    kist = keten(w, 4, 4)
    w.wacht(MINUUT)
    inhoud = w.op(*kist)["inhoud"]
    assert set(inhoud) == {item}
    assert minstens <= inhoud[item] <= hoogstens


@pytest.mark.parametrize("keten", [ketens.drill_belt_kist, ketens.drill_furnace_kist])
def test_zelfde_acties_zelfde_resultaat(w, keten):
    """Klaar-als van todo stap 1: 100 keer resetten, telkens exact hetzelfde."""
    beelden = set()
    for _ in range(50):
        w.reset(IJZER)
        keten(w, 4, 4)
        w.wacht(900)
        beelden.add(repr(w.toestand()))
    assert len(beelden) == 1


@pytest.mark.parametrize("keten", [ketens.drill_kist, ketens.drill_belt_kist, ketens.drill_furnace_kist])
def test_keten_valt_niet_stil_zonder_brandstof(w, keten):
    """Koen, 2026-12-31: de inserters vielen stil omdat ze maar 1 coal kregen."""
    w.reset(IJZER)
    keten(w, 4, 4)
    w.wacht(20 * MINUUT)
    assert [e["naam"] for e in w.toestand() if e.get("status") == "no_fuel"] == []
