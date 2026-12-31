import pytest

from game.wereld import NOORD, OOST, WEST, ZUID, Erts, SpelFout

IJZER = [Erts("iron-ore", 0, 0, 6, 6)]


def test_veld_is_leeg_na_reset(w):
    w.plaats("wooden-chest", 1, 1)
    w.reset()
    assert w.toestand() == []


def test_erts_van_vorige_ronde_is_weg(w):
    w.reset(IJZER)
    w.reset()
    assert w.plaats("burner-mining-drill", 1, 1).reden == "geen erts"


def test_erts_buiten_het_veld(w):
    with pytest.raises(SpelFout, match="buiten het veld"):
        w.reset([Erts("iron-ore", 30, 0, 6, 6)])


@pytest.mark.parametrize("naam, x, y, reden", [
    ("bestaat-niet", 1, 1, "onbekend"),
    ("wooden-chest", 32, 0, "buiten het veld"),
    ("wooden-chest", -1, 0, "buiten het veld"),
    ("stone-furnace", 31, 0, "buiten het veld"),
    ("stone-furnace", 9, 9, "bezet"),
    ("burner-mining-drill", 20, 20, "geen erts"),
])
def test_reden_als_plaatsen_mislukt(w, naam, x, y, reden):
    assert w.plaats("wooden-chest", 10, 10).ok
    r = w.plaats(naam, x, y)
    assert (r.ok, r.reden) == (False, reden)
    assert len(w.toestand()) == 1


def test_belt_wordt_niet_stil_vervangen(w):
    w.plaats("transport-belt", 5, 5, OOST)
    assert w.plaats("transport-belt", 5, 5, ZUID).reden == "bezet"
    assert w.op(5, 5)["richting"] == OOST


def test_positie_is_de_tegel_linksboven(w):
    w.plaats("stone-furnace", 0, 0)
    e = w.op(1, 1)
    assert (e["naam"], e["x"], e["y"], e["b"], e["h"]) == ("stone-furnace", 0, 0, 2, 2)
    assert w.op(2, 2) is None


@pytest.mark.parametrize("richting, van, naar", [
    (NOORD, (10, 11), (10, 9)), (OOST, (9, 10), (11, 10)),
    (ZUID, (10, 9), (10, 11)), (WEST, (11, 10), (9, 10)),
])
def test_inserter_wijst_naar_waar_hij_neerlegt(w, richting, van, naar):
    r = w.plaats("burner-inserter", 10, 10, richting)
    assert (r.invoer, r.uitvoer) == (van, naar)
    assert w.op(10, 10)["richting"] == richting


@pytest.mark.parametrize("richting", [NOORD, OOST, ZUID, WEST])
def test_drill_legt_zijn_erts_naast_zich(w, richting):
    w.reset(IJZER)
    x, y = w.plaats("burner-mining-drill", 2, 2, richting).uitvoer
    kant = {NOORD: y == 1, OOST: x == 4, ZUID: y == 4, WEST: x == 1}
    assert kant[richting]


def test_vullen(w):
    w.plaats("stone-furnace", 5, 5)
    assert w.vul(5, 5, "coal", 5).aantal == 5
    assert w.op(5, 5)["inhoud"] == {"coal": 5}
    assert w.vul(5, 5, "wooden-chest", 1).reden == "past niet"
    assert w.vul(5, 5, "bestaat-niet", 1).reden == "onbekend"
    assert w.vul(20, 20, "coal", 1).reden == "leeg"


def test_verwijderen(w):
    w.plaats("wooden-chest", 5, 5)
    assert w.verwijder(5, 5).ok
    assert w.verwijder(5, 5).reden == "leeg"


def test_status_zegt_waarom_iets_stilstaat(w):
    w.reset(IJZER)
    w.plaats("burner-mining-drill", 2, 2, OOST)
    w.wacht(60)
    assert w.op(2, 2)["status"] == "no_fuel"
