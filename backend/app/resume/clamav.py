"""A small client for clamd's INSTREAM command (documented in clamd(8)): send
`zINSTREAM\\0`, then chunks each prefixed by a 4-byte big-endian length, then a zero length.
clamd answers `stream: OK` or `stream: <name> FOUND`."""

import socket
import struct
from typing import Protocol

from app.resume.files import ResumeFileError

CHUNK = 64 * 1024


class Scanner(Protocol):
    def scan(self, data: bytes) -> None: ...


class ClamdScanner:
    def __init__(self, host: str, port: int, timeout: float = 10.0) -> None:
        self.host, self.port, self.timeout = host, port, timeout

    def scan(self, data: bytes) -> None:
        try:
            with socket.create_connection((self.host, self.port), timeout=self.timeout) as conn:
                conn.sendall(b"zINSTREAM\0")
                for start in range(0, len(data), CHUNK):
                    chunk = data[start : start + CHUNK]
                    conn.sendall(struct.pack(">I", len(chunk)) + chunk)
                conn.sendall(struct.pack(">I", 0))
                reply = b""
                while not reply.endswith(b"\0"):
                    part = conn.recv(4096)
                    if not part:
                        break
                    reply += part
        except OSError:
            raise ResumeFileError("scan_unavailable") from None
        answer = reply.rstrip(b"\0").decode("utf-8", "replace").strip()
        if answer.endswith("FOUND"):
            raise ResumeFileError("infected")
        if not answer.endswith("OK"):
            raise ResumeFileError("scan_unavailable")


def get_scanner(settings) -> Scanner | None:
    """The scanner to use, None when scanning is switched off (development and test only), or
    `scan_unavailable` when it is required but not configured."""
    if settings.CLAMAV_HOST:
        return ClamdScanner(settings.CLAMAV_HOST, settings.CLAMAV_PORT)
    if settings.RESUME_SCAN_REQUIRED:
        raise ResumeFileError("scan_unavailable")
    return None


def ping(host: str, port: int, timeout: float = 2.0) -> bool:
    """clamd answers `zPING\\0` with `PONG`."""
    try:
        with socket.create_connection((host, port), timeout=timeout) as conn:
            conn.sendall(b"zPING\0")
            reply = conn.recv(64)
    except OSError:
        return False
    return reply.rstrip(b"\0").strip() == b"PONG"
