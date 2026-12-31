"""Eigen testserver met eigen poorten, los van de server waarop Koen meekijkt."""

import pytest

from game.server import Server
from game.wereld import Wereld


@pytest.fixture(scope="session")
def _wereld():
    server = Server("test", 34297, 27115)
    server.stop()  # een vorige testronde kan afgebroken zijn
    rcon = server.start()
    try:
        yield Wereld(rcon)
    finally:
        rcon.sluit()
        server.stop()
        assert not server.draait()


@pytest.fixture
def w(_wereld):
    _wereld.reset()
    return _wereld
