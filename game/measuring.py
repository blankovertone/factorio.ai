"""A server of its own for a measurement, stopped again afterwards.

Its name, ports and core come from the same variables as those of the tests, so
a measurement and a test run in one worktree never run at the same time.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

from game.rcon import Rcon
from game.server import Server
from game.world import World


@contextmanager
def measuring_server() -> Iterator[Rcon]:
    game_port = int(os.environ.get("FACTORIO_TEST_GAME_PORT", 34297))
    server = Server(os.environ.get("FACTORIO_TEST_NAME", "test"), game_port,
                    int(os.environ.get("FACTORIO_TEST_RCON_PORT", 27115)), game_port // 2 % os.cpu_count())
    speed, World.speed = World.speed, 10_000
    rcon = server.start()
    try:
        yield rcon
    finally:
        World.speed = speed
        rcon.close()
        server.stop()
