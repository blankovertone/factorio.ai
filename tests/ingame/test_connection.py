import pytest

from game.server import Server, ServerError
from game.world import GameError, Ore, World


def test_run_lets_exactly_enough_ticks_pass(w):
    before = w.tick()
    w.run(500)
    after = w.tick()
    assert after - before == 500
    assert w.tick() == after  # after that time is frozen


def test_lua_error_is_reported(w):
    with pytest.raises(GameError):
        w.reset([Ore("does-not-exist", 0, 0, 1, 1)])


def test_large_reply_arrives_completely(w):
    text = w.rcon.command("/silent-command rcon.print(string.rep('x', 200000))").strip()
    assert text == "x" * 200000


def test_starting_twice_is_refused(w):
    with pytest.raises(ServerError, match="already running"):
        Server("test", 34297, 27115).start()


def test_invalid_name():
    with pytest.raises(ServerError, match="invalid name"):
        Server("../outside", 1, 2).is_running()


def test_connecting_to_a_running_server(w):
    rcon = Server("test", 34297, 27115).connect()
    assert rcon.command("/silent-command rcon.print('hello')").strip() == "hello"
    rcon.close()


def test_connecting_without_a_server():
    with pytest.raises(ServerError, match="not running"):
        Server("does-not-exist", 1, 2).connect()


def test_every_start_has_a_new_password_and_a_clean_world():
    s = Server("test-restart", 34298, 27116)
    s.stop()
    seen = set()
    try:
        for _ in range(2):
            rcon = s.start()
            seen.add(s._script("password"))
            w = World(rcon)
            assert w.state() == []  # Factorio saves the world on shutdown
            assert w.rcon.command("/silent-command rcon.print(#game.surfaces)").strip() == "1"
            w.reset()
            assert w.place("wooden-chest", 1, 1).ok
            World.map(rcon, 1)
            rcon.close()
            s.stop()
            assert not s.is_running()
    finally:
        s.stop()
    assert len(seen) == 2
