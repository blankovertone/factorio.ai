"""RCON: tekstcommando's sturen naar een draaiende Factorio-server."""

from __future__ import annotations

import socket
import struct

LOGIN, COMMANDO = 3, 2


class RconFout(Exception):
    pass


class Rcon:
    def __init__(self, poort: int, wachtwoord: str, host: str = "127.0.0.1", timeout: float = 30.0):
        self._nummer = 0
        try:
            self._sock = socket.create_connection((host, poort), timeout=timeout)
        except OSError as e:
            raise RconFout(f"geen server op {host}:{poort} ({e})") from e
        # Veel kleine berichten heen en weer: niet wachten om ze te bundelen.
        self._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try:
            self._stuur(LOGIN, wachtwoord)
            if self._lees()[0] != self._nummer:
                raise RconFout("wachtwoord geweigerd")
        except BaseException:
            self.sluit()
            raise

    def commando(self, tekst: str) -> str:
        self._stuur(COMMANDO, tekst)
        nummer, antwoord = self._lees()
        if nummer != self._nummer:
            raise RconFout(f"antwoord {nummer} hoort niet bij vraag {self._nummer}")
        return antwoord

    def sluit(self) -> None:
        self._sock.close()

    def _stuur(self, soort: int, tekst: str) -> None:
        self._nummer += 1
        inhoud = struct.pack("<ii", self._nummer, soort) + tekst.encode() + b"\0\0"
        try:
            self._sock.sendall(struct.pack("<i", len(inhoud)) + inhoud)
        except OSError as e:
            raise RconFout(f"verbinding verbroken ({e})") from e

    def _lees(self) -> tuple[int, str]:
        (lengte,) = struct.unpack("<i", self._ontvang(4))
        inhoud = self._ontvang(lengte)
        (nummer,) = struct.unpack("<i", inhoud[:4])
        return nummer, inhoud[8:-2].decode()

    def _ontvang(self, n: int) -> bytes:
        # recv geeft soms maar een deel: doorlezen tot alles er is.
        stukken = b""
        while len(stukken) < n:
            try:
                stuk = self._sock.recv(n - len(stukken))
            except OSError as e:
                raise RconFout(f"geen antwoord van de server ({e})") from e
            if not stuk:
                raise RconFout("de server heeft de verbinding gesloten")
            stukken += stuk
        return stukken
