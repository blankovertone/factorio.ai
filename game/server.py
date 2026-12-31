"""Start and stop Factorio servers in Ubuntu (WSL)."""

from __future__ import annotations

import secrets
import subprocess
import time
from pathlib import Path

from game.rcon import Rcon, RconError

HERE = Path(__file__).resolve().parent


class ServerError(Exception):
    pass


def _wsl_path(path: Path) -> str:
    return f"/mnt/{path.drive[0].lower()}{path.as_posix()[2:]}"


class Server:
    """One server. `name` sets its directory in Ubuntu: ~/factorio-ai/<name>.

    With `core` it only uses that processor core. For training: Factorio's
    threads wait for each other every tick, and with a small factory waking up
    another core costs far more than the work itself (F63)."""

    def __init__(self, name: str, game_port: int, rcon_port: int, core: int | None = None):
        self.name, self.game_port, self.rcon_port, self.core = name, game_port, rcon_port, core

    def start(self) -> Rcon:
        # A new password on every start, so there is never one in the code.
        password = secrets.token_hex(16)
        self._script("start", str(self.game_port), str(self.rcon_port), password,
                     _wsl_path(HERE / "config"), "" if self.core is None else str(self.core))
        self._keep_ubuntu_awake()
        deadline = time.monotonic() + 30
        while True:
            try:
                return Rcon(self.rcon_port, password)
            except RconError as e:
                if not self.is_running() or time.monotonic() > deadline:
                    log = self._script("log")
                    self.stop()
                    raise ServerError(f"server {self.name} does not start: {e}\n{log}") from e
                time.sleep(0.2)

    def connect(self) -> Rcon:
        """Connect to a server that is already running."""
        return Rcon(self.rcon_port, self._script("password"))

    def is_running(self) -> bool:
        return self._script("status") == "running"

    def stop(self) -> None:
        self._script("stop")

    def _keep_ubuntu_awake(self) -> None:
        """WSL shuts Ubuntu down, with every server in it, once no wsl.exe
        session is open; programs running inside do not count. This session
        outlives us and ends by itself when the server is gone."""
        flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
        # Another directory, or the project could not be moved while it runs.
        subprocess.Popen(self._command("hold"), cwd=Path.home(), creationflags=flags,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _command(self, action: str, *args: str) -> list[str]:
        # --exec: no shell in between, so spaces in the path are harmless.
        return ["wsl.exe", "--exec", "bash", _wsl_path(HERE / "server.sh"), action, self.name, *args]

    def _script(self, action: str, *args: str) -> str:
        r = subprocess.run(self._command(action, *args), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
        if r.returncode:
            raise ServerError(f"{action} {self.name}: {r.stderr.strip() or r.stdout.strip()}")
        return r.stdout.strip()
