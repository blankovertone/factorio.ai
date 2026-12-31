"""Todo 2.6: de plaatketen op tien echte Factorio-kaarten."""

import pytest

from game import ketens
from game.wereld import SpelFout, Wereld


@pytest.mark.parametrize("nummer", range(1, 11))
def test_platen_op_een_echte_kaart(w, nummer):
    k = Wereld.kaart(w.rcon, nummer)
    k.ruim_op()
    kist = ketens.bouw_op_kaart(k)
    k.wacht(3600)
    inhoud = k.op(*kist)["inhoud"]
    k.ruim_op()
    assert set(inhoud) == {"iron-plate"}
    assert 12 <= inhoud["iron-plate"] <= 14


def test_kaarten_verschillen_en_blijven_zichzelf(w):
    kaarten = [Wereld.kaart(w.rcon, n) for n in range(1, 11)]
    assert len({repr(k.terrein()) for k in kaarten}) == 10
    assert kaarten[0].terrein() == Wereld.kaart(w.rcon, 1).terrein()


def test_opruimen_laat_het_terrein_staan(w):
    k = Wereld.kaart(w.rcon, 2)
    k.ruim_op()
    voor = k.terrein()
    assert k.plaats("wooden-chest", *ketens.zoek_plek(*voor)).ok
    assert k.terrein() != voor
    k.ruim_op()
    assert k.terrein() == voor


def test_echte_kaart_wordt_nooit_platgelegd(w):
    with pytest.raises(SpelFout, match="niet platgelegd"):
        Wereld.kaart(w.rcon, 1).reset()
