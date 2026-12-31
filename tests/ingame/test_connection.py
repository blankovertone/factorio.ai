import subprocess
import sys
import time
from pathlib import Path

import pytest

from game import watch

from game.server import Server, ServerError
from game.world import GameError, Ore, World


def test_run_lets_exactly_enough_ticks_pass(w):
    before = w.tick()
    w.run(500)
    after = w.tick()
    assert after - before == 500
    assert w.tick() == after  # after that time is frozen


@pytest.mark.parametrize("ticks", [1, 7, 60, 3600, 36_000])
def test_waiting_changes_nothing_about_the_ticks_and_rarely_asks(w, monkeypatch, ticks):
    """Every question slows the server down (F63)."""
    # The usual speed. At 10000 it expects to be done much sooner than a busy pc
    # can manage, and then it does ask more often.
    monkeypatch.setattr(World, "speed", 1000)
    asked, slept, sleep = [], [], time.sleep
    command = w.rcon.command
    monkeypatch.setattr(w.rcon, "command", lambda text: asked.append(text) or command(text))
    monkeypatch.setattr(time, "sleep", lambda s: slept.append(s) or sleep(s))
    before = w.tick()
    asked.clear()
    w.run(ticks)
    questions = len(asked) - 1  # the first one starts the run
    assert w.tick() - before == ticks
    if ticks <= 60:
        assert slept == []  # sleeping costs more than such a short run
    else:
        assert slept and questions < 60


def test_lua_error_is_reported(w):
    with pytest.raises(GameError):
        w.reset([Ore("does-not-exist", 0, 0, 1, 1)])


def test_large_reply_arrives_completely(w):
    text = w.rcon.command("/silent-command rcon.print(string.rep('x', 200000))").strip()
    assert text == "x" * 200000


def test_starting_twice_is_refused(w, server):
    with pytest.raises(ServerError, match="already running"):
        server.start()


def test_invalid_name():
    with pytest.raises(ServerError, match="invalid name"):
        Server("../outside", 1, 2).is_running()


def test_connecting_to_a_running_server(w, server):
    rcon = server.connect()
    assert rcon.command("/silent-command rcon.print('hello')").strip() == "hello"
    rcon.close()


def test_connecting_without_a_server():
    with pytest.raises(ServerError, match="not running"):
        Server("does-not-exist", 1, 2).connect()


def ubuntu(command):
    return subprocess.run(["wsl.exe", "--exec", "bash", "-c", command],
                          capture_output=True, text=True, check=True, timeout=30).stdout.strip()


def test_stale_pid_file_never_stops_another_server(w, server):
    """After a crash a pid file can point to a server that started later."""
    stale = Server(f"{server.name}-stale", 1, 2)
    folder = f"$HOME/factorio-ai/{stale.name}"
    ubuntu(f"mkdir -p {folder} && cp $HOME/factorio-ai/{server.name}/pid {folder}/pid")
    try:
        assert not stale.is_running()
        stale.stop()
        assert server.is_running()
        assert ubuntu(f"ls {folder}") == ""
    finally:
        ubuntu(f"rm -r {folder}")


def cores(server):
    # The threads too, not only the process.
    out = ubuntu(f"taskset -acp $(cat $HOME/factorio-ai/{server.name}/pid)")
    return {line.split(": ")[1] for line in out.splitlines()}


def test_server_stays_on_its_core(restart_server):
    restart_server.core = 3
    restart_server.start().close()
    assert cores(restart_server) == {"3"}


def test_no_core_means_all_cores(restart_server):
    restart_server.core = None
    restart_server.start().close()
    assert cores(restart_server) == {f"0-{int(ubuntu('nproc')) - 1}"}
    assert watch.SERVER.core is None  # Koen's server is never pinned


def test_core_that_does_not_exist(restart_server):
    restart_server.core = 999
    with pytest.raises(ServerError, match="affinity"):
        restart_server.start()


def holders(pid):
    """How many sessions keep Ubuntu awake for the server with this pid."""
    return int(ubuntu(f"pgrep -fxc 'tail --pid={pid} -f /dev/null' || true"))


def wait_until_gone(pid):
    deadline = time.monotonic() + 10
    while holders(pid) and time.monotonic() < deadline:
        time.sleep(0.2)
    return holders(pid) == 0


def test_ubuntu_is_kept_awake_after_the_starting_program_ended(restart_server):
    """WSL shuts Ubuntu down, servers included, when no session is open."""
    s = restart_server
    subprocess.run([sys.executable, "-c", "from game.server import Server; "
                    f"Server('{s.name}', {s.game_port}, {s.rcon_port}).start().close()"],
                   cwd=Path(__file__).parents[2], check=True, timeout=60)
    pid = ubuntu(f"cat $HOME/factorio-ai/{s.name}/pid")
    assert s.is_running() and holders(pid) == 1
    s.stop()
    assert wait_until_gone(pid)


def test_nothing_is_left_behind_after_a_crash(restart_server):
    restart_server.start().close()
    pid = ubuntu(f"cat $HOME/factorio-ai/{restart_server.name}/pid")
    assert holders(pid) == 1
    ubuntu(f"kill -9 {pid}")
    assert wait_until_gone(pid)


def test_every_start_has_a_new_password_and_a_clean_world(restart_server):
    s = restart_server
    seen = set()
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
        assert ubuntu(f"ls $HOME/factorio-ai/{s.name}/pid 2>/dev/null || echo gone") == "gone"
    assert len(seen) == 2
