"""The connection itself, against a fake server. Does not need Factorio."""

import socket
import struct
import threading

import pytest

from game.rcon import Rcon, RconError


def packet(request_id, text):
    body = struct.pack("<ii", request_id, 0) + text.encode() + b"\0\0"
    return struct.pack("<i", len(body)) + body


def receive(sock):
    try:
        return sock.recv(4)
    except OSError:  # the client hung up; that is part of some tests
        return b""


@pytest.fixture
def fake_server():
    """Answers the n-th request with reply(n, request_id), a list of byte chunks."""
    listener = socket.create_server(("127.0.0.1", 0))

    def start(reply):
        def work():
            sock, _ = listener.accept()
            with sock:
                n = 0
                while head := receive(sock):
                    request = sock.recv(struct.unpack("<i", head)[0])
                    chunks = reply(n, struct.unpack("<i", request[:4])[0])
                    if chunks is None:
                        return
                    for c in chunks:
                        sock.sendall(c)
                    n += 1
        threading.Thread(target=work, daemon=True).start()
        return listener.getsockname()[1]

    yield start
    listener.close()


def test_reply_in_chunks_is_joined(fake_server):
    def reply(n, request_id):
        p = packet(request_id, "é" * 5000 if n else "")
        return [p[i:i + 700] for i in range(0, len(p), 700)]
    r = Rcon(fake_server(reply), "x")
    assert r.command("question") == "é" * 5000
    r.close()


def test_wrong_password(fake_server):
    with pytest.raises(RconError, match="password"):
        Rcon(fake_server(lambda n, request_id: [packet(-1, "")]), "wrong")


def test_server_that_disappears(fake_server):
    r = Rcon(fake_server(lambda n, request_id: [packet(request_id, "")] if n == 0 else None), "x")
    with pytest.raises(RconError):
        r.command("question")
    r.close()


def test_reply_to_another_request(fake_server):
    r = Rcon(fake_server(lambda n, request_id: [packet(request_id if n == 0 else 99, "")]), "x")
    with pytest.raises(RconError, match="does not belong"):
        r.command("question")
    r.close()


def test_after_a_timeout_the_connection_is_closed(fake_server):
    """The late reply used to be taken for the answer to the next command."""
    may_answer = threading.Event()

    def reply(n, request_id):
        if n == 1:
            may_answer.wait(5)
        return [packet(request_id, f"answer {n}")]
    r = Rcon(fake_server(reply), "x", timeout=0.2)
    with pytest.raises(RconError, match="connect again"):
        r.command("slow")
    may_answer.set()
    for _ in range(2):
        with pytest.raises(RconError, match="closed.*connect again"):
            r.command("next")


def test_no_server():
    with socket.create_server(("127.0.0.1", 0)) as s:
        port = s.getsockname()[1]
    with pytest.raises(RconError, match="no server"):
        Rcon(port, "x", timeout=5)
