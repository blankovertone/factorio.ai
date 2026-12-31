"""RCON: send text commands to a running Factorio server."""

from __future__ import annotations

import socket
import struct

LOGIN, COMMAND = 3, 2


class RconError(Exception):
    pass


class Rcon:
    def __init__(self, port: int, password: str, host: str = "127.0.0.1", timeout: float = 30.0):
        self._request_id = 0
        self._closed = False
        try:
            self._sock = socket.create_connection((host, port), timeout=timeout)
        except OSError as e:
            raise RconError(f"no server at {host}:{port} ({e})") from e
        # Many small messages back and forth: do not wait to bundle them.
        self._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try:
            self._send(LOGIN, password)
            if self._read()[0] != self._request_id:
                raise RconError("password rejected")
        except BaseException:
            self.close()
            raise

    def command(self, text: str) -> str:
        """After any error the connection is closed: a reply that arrives late
        would otherwise be taken for the answer to the next command."""
        if self._closed:
            raise RconError("the connection is closed; connect again")
        try:
            self._send(COMMAND, text)
            request_id, reply = self._read()
            if request_id != self._request_id:
                raise RconError(f"reply {request_id} does not belong to request {self._request_id}")
            return reply
        except RconError as e:
            self.close()
            raise RconError(f"{e}; connection closed, connect again") from e
        except BaseException:  # Ctrl+C while waiting leaves a reply behind too
            self.close()
            raise

    def close(self) -> None:
        self._closed = True
        self._sock.close()

    def _send(self, kind: int, text: str) -> None:
        self._request_id += 1
        body = struct.pack("<ii", self._request_id, kind) + text.encode() + b"\0\0"
        try:
            self._sock.sendall(struct.pack("<i", len(body)) + body)
        except OSError as e:
            raise RconError(f"connection lost ({e})") from e

    def _read(self) -> tuple[int, str]:
        (length,) = struct.unpack("<i", self._receive(4))
        body = self._receive(length)
        (request_id,) = struct.unpack("<i", body[:4])
        return request_id, body[8:-2].decode()

    def _receive(self, n: int) -> bytes:
        # recv may return only part of the data: keep reading until complete.
        data = b""
        while len(data) < n:
            try:
                chunk = self._sock.recv(n - len(data))
            except OSError as e:
                raise RconError(f"no reply from the server ({e})") from e
            if not chunk:
                raise RconError("the server closed the connection")
            data += chunk
        return data
