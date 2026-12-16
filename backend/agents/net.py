"""SSRF-safe HTTP fetching. Every outbound request made by the discovery engine goes through here.

Rules: http/https only, default ports only, no credentials in URLs, every resolved address must
be public, the connection is pinned to the validated address (no DNS rebinding between check
and connect), redirects are followed manually and re-validated, and bodies are size-capped.
"""

import ipaddress
import json
import socket
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx

from app.core.text import host_encodes

Resolver = Callable[[str], list[str]]
_BLOCKED_V4 = [ipaddress.ip_network(n) for n in ("100.64.0.0/10", "192.0.0.0/24", "198.18.0.0/15")]


class FetchError(Exception):
    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


@dataclass
class FetchResult:
    status: int
    url: str
    headers: dict[str, str]
    body: bytes


def is_public_ip(value: str) -> bool:
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or not ip.is_global
    ):
        return False
    return not (isinstance(ip, ipaddress.IPv4Address) and any(ip in n for n in _BLOCKED_V4))


def default_resolver(host: str) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror as err:
        raise FetchError("network", f"dns: {err}") from None
    except UnicodeError:
        raise FetchError("host", "not a valid host name") from None
    return sorted({info[4][0] for info in infos})


def _user_agent() -> str:
    from app.core.config import get_settings

    return f"JobOrbitBot/1.0 (+{get_settings().FRONTEND_ORIGIN}/about)"


def _validate(url: str, resolver: Resolver) -> tuple[str, str, str]:
    """Return (host, pinned_ip, url) or raise FetchError."""
    if any(ord(c) < 32 or ord(c) == 127 for c in url):
        raise FetchError("host", "control characters in url")
    try:
        parts = urlsplit(url)
    except ValueError:
        raise FetchError("host", "malformed url") from None
    if parts.scheme not in ("http", "https"):
        raise FetchError("scheme", parts.scheme or "none")
    if parts.username or parts.password or not parts.hostname:
        raise FetchError("host", "credentials or missing host")
    try:
        port = parts.port
    except ValueError:
        raise FetchError("host", "bad port") from None
    if port not in (None, 80, 443):
        raise FetchError("host", f"port {port}")
    host = parts.hostname
    if not host_encodes(host):
        raise FetchError("host", "not a valid host name")
    try:
        ipaddress.ip_address(host)
        addresses = [host]
    except ValueError:
        addresses = resolver(host)
    if not addresses or not all(is_public_ip(a) for a in addresses):
        raise FetchError("blocked_ip", host)
    return host, addresses[0], url


def _pinned_url(url: str, ip: str) -> str:
    parts = urlsplit(url)
    netloc = f"[{ip}]" if ":" in ip else ip
    return urlunsplit((parts.scheme, netloc, parts.path or "/", parts.query, ""))


def safe_fetch(
    url: str,
    *,
    accept: str = "application/json",
    max_bytes: int = 10_485_760,
    timeout: float = 15.0,
    max_redirects: int = 5,
    resolver: Resolver = default_resolver,
) -> FetchResult:
    current = url
    with httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False) as client:
        for _ in range(max_redirects + 1):
            host, ip, current = _validate(current, resolver)
            headers = {"Host": host, "User-Agent": _user_agent(), "Accept": accept}
            try:
                with client.stream(
                    "GET",
                    _pinned_url(current, ip),
                    headers=headers,
                    extensions={"sni_hostname": host},
                ) as response:
                    if response.is_redirect and response.headers.get("location"):
                        try:
                            current = urljoin(current, response.headers["location"])
                        except ValueError:
                            raise FetchError("host", "malformed redirect") from None
                        continue
                    chunks, size = [], 0
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > max_bytes:
                            raise FetchError("too_large", f"> {max_bytes} bytes")
                        chunks.append(chunk)
                    return FetchResult(
                        response.status_code, current, dict(response.headers), b"".join(chunks)
                    )
            except httpx.TimeoutException:
                raise FetchError("timeout", host) from None
            except httpx.InvalidURL:
                raise FetchError("host", "malformed url") from None
            except httpx.HTTPError as err:
                raise FetchError("network", f"{host}: {type(err).__name__}") from None
    raise FetchError("too_many_redirects", url)


def fetch_json(url: str, **kwargs: Any) -> Any:
    result = safe_fetch(url, **kwargs)
    if result.status >= 400:
        raise FetchError(f"http_{result.status}", url)
    try:
        return json.loads(result.body)
    except (ValueError, UnicodeDecodeError):
        raise FetchError("bad_json", url) from None


class PacedFetch:
    """Wraps a fetch function so requests to the same host start at least `min_interval_s`
    apart. Many boards share one host (every Greenhouse board is boards-api.greenhouse.io,
    every Lever apply page is jobs.lever.co), so pacing is per host, not per source."""

    def __init__(
        self,
        fetch: Callable[..., Any],
        min_interval_s: float = 1.0,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.fetch = fetch
        self.min_interval_s = min_interval_s
        self._clock = clock
        self._sleep = sleep
        self._last: dict[str, float] = {}
        self._lock = threading.Lock()

    def __call__(self, url: str, *args: Any, **kwargs: Any) -> Any:
        host = (urlsplit(url).hostname or "").lower()
        with self._lock:
            last = self._last.get(host)
            if last is not None:
                wait = self.min_interval_s - (self._clock() - last)
                if wait > 0:
                    self._sleep(wait)
            self._last[host] = self._clock()
        return self.fetch(url, *args, **kwargs)
