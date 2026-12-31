"""A separate test server with its own ports, apart from the one Koen watches.

Two worktrees can test side by side when one of them sets another name and
other ports, for example FACTORIO_TEST_NAME=fix, FACTORIO_TEST_GAME_PORT=34330
and FACTORIO_TEST_RCON_PORT=27230. The restart test uses the next port of each.

FACTORIO_TEST_CORE=4 tests the way training runs: the server on that one
processor core and game speed 10000.
"""

import os

import pytest

from game.server import Server
from game.world import World

NAME = os.environ.get("FACTORIO_TEST_NAME", "test")
GAME_PORT = int(os.environ.get("FACTORIO_TEST_GAME_PORT", 34297))
RCON_PORT = int(os.environ.get("FACTORIO_TEST_RCON_PORT", 27115))
CORE = int(os.environ["FACTORIO_TEST_CORE"]) if "FACTORIO_TEST_CORE" in os.environ else None
if CORE is not None:
    World.speed = 10_000


@pytest.fixture(scope="session")
def server():
    server = Server(NAME, GAME_PORT, RCON_PORT, CORE)
    server.stop()  # an earlier test run may have been interrupted
    yield server
    server.stop()
    assert not server.is_running()


@pytest.fixture
def restart_server():
    server = Server(f"{NAME}-restart", GAME_PORT + 1, RCON_PORT + 1, CORE)
    server.stop()
    yield server
    server.stop()


@pytest.fixture(scope="session")
def _world(server):
    rcon = server.start()
    yield World(rcon)
    rcon.close()


@pytest.fixture
def w(_world):
    _world.reset()
    return _world


@pytest.fixture
def lua():
    """Looks into the game directly, past the code under test. `s` is the surface."""
    def run(world, code):
        return world.rcon.command(f"/silent-command local s = game.surfaces['{world.surface}'] {code}").strip()
    return run
