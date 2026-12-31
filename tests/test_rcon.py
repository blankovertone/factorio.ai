"""De verbinding zelf, tegen een nagebootste server. Heeft Factorio niet nodig."""

import socket
import struct
import threading

import pytest

from game.rcon import Rcon, RconFout


def pakket(nummer, tekst):
    inhoud = struct.pack("<ii", nummer, 0) + tekst.encode() + b"\0\0"
    return struct.pack("<i", len(inhoud)) + inhoud


@pytest.fixture
def nepserver():
    """Geeft de n-de vraag aan antwoord(n, nummer), dat stukken bytes teruggeeft."""
    luister = socket.create_server(("127.0.0.1", 0))

    def start(antwoord):
        def werk():
            sock, _ = luister.accept()
            with sock:
                n = 0
                while kop := sock.recv(4):
                    vraag = sock.recv(struct.unpack("<i", kop)[0])
                    stukken = antwoord(n, struct.unpack("<i", vraag[:4])[0])
                    if stukken is None:
                        return
                    for s in stukken:
                        sock.sendall(s)
                    n += 1
        threading.Thread(target=werk, daemon=True).start()
        return luister.getsockname()[1]

    yield start
    luister.close()


def test_antwoord_in_losse_stukken_wordt_samengevoegd(nepserver):
    def antwoord(n, nummer):
        p = pakket(nummer, "é" * 5000 if n else "")
        return [p[i:i + 700] for i in range(0, len(p), 700)]
    r = Rcon(nepserver(antwoord), "x")
    assert r.commando("vraag") == "é" * 5000
    r.sluit()


def test_fout_wachtwoord(nepserver):
    with pytest.raises(RconFout, match="wachtwoord"):
        Rcon(nepserver(lambda n, nummer: [pakket(-1, "")]), "fout")


def test_server_die_wegvalt(nepserver):
    r = Rcon(nepserver(lambda n, nummer: [pakket(nummer, "")] if n == 0 else None), "x")
    with pytest.raises(RconFout):
        r.commando("vraag")
    r.sluit()


def test_antwoord_op_een_andere_vraag(nepserver):
    r = Rcon(nepserver(lambda n, nummer: [pakket(nummer if n == 0 else 99, "")]), "x")
    with pytest.raises(RconFout, match="hoort niet bij"):
        r.commando("vraag")
    r.sluit()


def test_geen_server():
    with socket.create_server(("127.0.0.1", 0)) as s:
        poort = s.getsockname()[1]
    with pytest.raises(RconFout, match="geen server"):
        Rcon(poort, "x", timeout=5)
