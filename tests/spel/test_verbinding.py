import pytest

from game.server import Server, ServerFout
from game.wereld import Erts, SpelFout, Wereld


def test_wacht_laat_precies_genoeg_ticks_lopen(w):
    voor = w.tick()
    w.wacht(500)
    na = w.tick()
    assert na - voor == 500
    assert w.tick() == na  # daarna staat de tijd stil


def test_fout_in_lua_wordt_gemeld(w):
    with pytest.raises(SpelFout):
        w.reset([Erts("bestaat-niet", 0, 0, 1, 1)])


def test_groot_antwoord_komt_volledig_aan(w):
    tekst = w.rcon.commando("/silent-command rcon.print(string.rep('x', 200000))").strip()
    assert tekst == "x" * 200000


def test_twee_keer_starten_wordt_geweigerd(w):
    with pytest.raises(ServerFout, match="draait al"):
        Server("test", 34297, 27115).start()


def test_ongeldige_naam():
    with pytest.raises(ServerFout, match="ongeldige naam"):
        Server("../weg", 1, 2).draait()


def test_aansluiten_op_een_draaiende_server(w):
    rcon = Server("test", 34297, 27115).verbind()
    assert rcon.commando("/silent-command rcon.print('hallo')").strip() == "hallo"
    rcon.sluit()


def test_aansluiten_zonder_server():
    with pytest.raises(ServerFout, match="draait niet"):
        Server("bestaat-niet", 1, 2).verbind()


def test_elke_start_nieuw_wachtwoord_en_schone_wereld():
    s = Server("test-herstart", 34298, 27116)
    gezien = set()
    try:
        for _ in range(2):
            rcon = s.start()
            gezien.add(s._script("wachtwoord"))
            w = Wereld(rcon)
            assert w.toestand() == []  # Factorio bewaart de wereld bij het stoppen
            assert w.rcon.commando("/silent-command rcon.print(#game.surfaces)").strip() == "1"
            w.reset()
            assert w.plaats("wooden-chest", 1, 1).ok
            Wereld.kaart(rcon, 1)
            rcon.sluit()
            s.stop()
            assert not s.draait()
    finally:
        s.stop()
    assert len(gezien) == 2
