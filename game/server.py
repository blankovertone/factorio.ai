"""Factorio-servers starten en stoppen in Ubuntu (WSL)."""

from __future__ import annotations

import secrets
import subprocess
import time
from pathlib import Path

from game.rcon import Rcon, RconFout

HIER = Path(__file__).resolve().parent


class ServerFout(Exception):
    pass


def _wsl_pad(pad: Path) -> str:
    return f"/mnt/{pad.drive[0].lower()}{pad.as_posix()[2:]}"


class Server:
    """Eén server. `naam` bepaalt de map in Ubuntu: ~/factorio-ai/<naam>."""

    def __init__(self, naam: str, spelpoort: int, rconpoort: int):
        self.naam, self.spelpoort, self.rconpoort = naam, spelpoort, rconpoort

    def start(self) -> Rcon:
        # Elke start een nieuw wachtwoord: er staat er nooit een in de code.
        wachtwoord = secrets.token_hex(16)
        self._script("start", str(self.spelpoort), str(self.rconpoort), wachtwoord,
                     _wsl_pad(HIER / "config"))
        einde = time.monotonic() + 30
        while True:
            try:
                return Rcon(self.rconpoort, wachtwoord)
            except RconFout as e:
                if not self.draait() or time.monotonic() > einde:
                    log = self._script("log")
                    self.stop()
                    raise ServerFout(f"server {self.naam} start niet: {e}\n{log}") from e
                time.sleep(0.2)

    def verbind(self) -> Rcon:
        """Aansluiten op een server die al draait."""
        return Rcon(self.rconpoort, self._script("wachtwoord"))

    def draait(self) -> bool:
        return self._script("status") == "draait"

    def stop(self) -> None:
        self._script("stop")

    def _script(self, actie: str, *rest: str) -> str:
        # --exec: geen shell ertussen, dus geen gedoe met spaties in het pad.
        r = subprocess.run(["wsl.exe", "--exec", "bash", _wsl_pad(HIER / "server.sh"), actie, self.naam, *rest],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        if r.returncode:
            raise ServerFout(f"{actie} {self.naam}: {r.stderr.strip() or r.stdout.strip()}")
        return r.stdout.strip()
