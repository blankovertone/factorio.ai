"""Een plek zoeken op een getekend kaartje. Heeft Factorio niet nodig."""

from game.ketens import zoek_plek

LEEG = ["." * 8] * 3


def test_vindt_de_enige_plek():
    erts = ["........", ".ii.....", ".ii....."]
    assert zoek_plek(LEEG, erts) == (1, 1)


def test_drill_moet_volledig_op_erts():
    assert zoek_plek(LEEG, ["........", ".ii.....", ".i......"]) is None


def test_ander_erts_telt_niet():
    assert zoek_plek(LEEG, ["........", ".kk.....", ".kk....."]) is None


def test_hindernis_op_de_plek_van_de_kist():
    grond = ["........", "......T.", "........"]
    assert zoek_plek(grond, ["........", ".ii.....", ".ii....."]) is None


def test_keten_valt_niet_buiten_het_veld():
    erts = ["........", "....ii..", "....ii.."]
    assert zoek_plek(LEEG, erts) is None
