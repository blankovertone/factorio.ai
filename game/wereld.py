"""Het bouwveld: plaatsen, vullen, tijd laten lopen en kijken wat er gebeurt."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from game.rcon import Rcon

LUA = Path(__file__).resolve().parent / "lua"
NOORD, OOST, ZUID, WEST = 0, 2, 4, 6
VERWACHTE_VERSIE = "1.1.110"


class SpelFout(Exception):
    """Het commando zelf ging stuk. Een mislukte bouwactie is geen SpelFout."""


@dataclass(frozen=True)
class Erts:
    soort: str
    x: int
    y: int
    b: int
    h: int
    aantal: int = 1000


@dataclass(frozen=True)
class Resultaat:
    ok: bool
    reden: str | None = None
    uitvoer: tuple[int, int] | None = None
    invoer: tuple[int, int] | None = None
    aantal: int | None = None


@lru_cache
def _lees_lua(naam: str) -> str:
    return (LUA / f"{naam}.lua").read_text(encoding="utf-8")


class Wereld:
    """Vierkant bouwveld vanaf (x0, y0). Posities in de acties zijn tegels
    binnen het veld; (0, 0) is linksboven."""

    def __init__(self, rcon: Rcon, x0: int = 8, y0: int = -16, breedte: int = 32, hoogte: int = 32):
        self.rcon = rcon
        self.x0, self.y0 = x0, y0
        self.gebied = {"x": x0, "y": y0, "b": breedte, "h": hoogte}
        # Factorio beantwoordt het eerste Lua-commando op een map alleen met
        # een waarschuwing; dat eerste laten we dus verloren gaan.
        rcon.commando("/silent-command rcon.print('')")
        versie = self._lua("begin")["versie"]
        if versie != VERWACHTE_VERSIE:
            raise SpelFout(f"Factorio {versie} in plaats van {VERWACHTE_VERSIE}")

    def reset(self, erts: list[Erts] = ()) -> None:
        self._lua("tijd", ticks=0, snelheid=1000)
        velden = [{"soort": e.soort, "x": e.x + self.x0, "y": e.y + self.y0, "b": e.b, "h": e.h,
                   "aantal": e.aantal} for e in erts]
        r = self._lua("reset", gebied=self.gebied, erts=velden)
        if not r["ok"]:
            raise SpelFout(r["reden"])

    def plaats(self, naam: str, x: int, y: int, richting: int = NOORD) -> Resultaat:
        return self._actie("plaats", naam=naam, x=x, y=y, richting=richting, gebied=self.gebied)

    def verwijder(self, x: int, y: int) -> Resultaat:
        return self._actie("verwijder", x=x, y=y)

    def vul(self, x: int, y: int, item: str, aantal: int) -> Resultaat:
        return self._actie("vul", x=x, y=y, item=item, aantal=aantal)

    def toestand(self) -> list[dict]:
        entiteiten = self._lua("toestand", gebied=self.gebied)["entiteiten"] or []
        for e in entiteiten:
            e["x"] -= self.x0
            e["y"] -= self.y0
            e["inhoud"] = e["inhoud"] or {}
        return list(entiteiten)

    def op(self, x: int, y: int) -> dict | None:
        for e in self.toestand():
            if e["x"] <= x < e["x"] + e["b"] and e["y"] <= y < e["y"] + e["h"]:
                return e
        return None

    def wacht(self, ticks: int, snelheid: float = 1000) -> None:
        """Laat precies `ticks` ticks lopen; daarna staat de tijd weer stil."""
        if ticks <= 0:
            return
        self._lua("tijd", ticks=ticks, snelheid=snelheid)
        einde = time.monotonic() + 30 + ticks / 60
        while self._lua("tijd_over")["over"] > 0:
            if time.monotonic() > einde:
                raise SpelFout(f"{ticks} ticks duren te lang")

    def tick(self) -> int:
        return self._lua("tijd_over")["tick"]

    def laat_lopen(self) -> None:
        self._lua("loop")

    def zeg(self, tekst: str) -> None:
        self._lua("zeg", tekst=tekst)

    def maak_toeschouwers(self) -> int:
        g = self.gebied
        return self._lua("kijken", x=g["x"] + g["b"] // 2, y=g["y"] + g["h"] // 2)["aantal"]

    def _actie(self, naam: str, /, **args) -> Resultaat:
        r = self._lua(naam, **{**args, "x": args["x"] + self.x0, "y": args["y"] + self.y0})
        plek = lambda k: (r[k]["x"] - self.x0, r[k]["y"] - self.y0) if k in r else None
        return Resultaat(r["ok"], r.get("reden"), plek("uitvoer"), plek("invoer"), r.get("aantal"))

    def _lua(self, naam: str, /, **args) -> dict:
        tekst = json.dumps(args)
        code = (f"/silent-command local a = game.json_to_table([==[{tekst}]==])\n"
                "local ok, r = pcall(function()\n"
                f"{_lees_lua('basis')}\n{_lees_lua(naam)}\nend)\n"
                "rcon.print(game.table_to_json(ok and r or {lua_fout = tostring(r)}))")
        antwoord = self.rcon.commando(code).strip()
        try:
            r = json.loads(antwoord)
        except ValueError:
            raise SpelFout(f"{naam}: {antwoord or 'leeg antwoord'}") from None
        if "lua_fout" in r:
            raise SpelFout(f"{naam}: {r['lua_fout']}")
        return r
