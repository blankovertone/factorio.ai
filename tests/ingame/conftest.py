"""A separate test server with its own ports, apart from the one Koen watches."""

import pytest

from game.server import Server
from game.world import World


@pytest.fixture(scope="session")
def _world():
    server = Server("test", 34297, 27115)
    server.stop()  # an earlier test run may have been interrupted
    rcon = server.start()
    try:
        yield World(rcon)
    finally:
        rcon.close()
        server.stop()
        assert not server.is_running()


@pytest.fixture
def w(_world):
    _world.reset()
    return _world
