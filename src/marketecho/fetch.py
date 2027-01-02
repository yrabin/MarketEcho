"""Fetch user-listed web pages without reaching private networks."""
from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

AGENT = "MarketEcho-personal/0.4"
MAX_BYTES = 2_000_000
TIMEOUT = 10
REDIRECTS = 3


class FetchError(RuntimeError):
    pass


def resolve(host: str, port: int) -> list:
    return [info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]


class Fetcher:
    def __init__(self, resolver=resolve, allow_private=False):
        self.resolver, self.allow_private = resolver, allow_private
        self.robots = {}

    def address(self, host: str, port: int) -> str:
        try:
            addresses = self.resolver(host, port)
        except OSError as exc:
            raise FetchError(f"cannot find {host}") from exc
        if not addresses:
            raise FetchError(f"cannot find {host}")
        if not self.allow_private and not all(ipaddress.ip_address(a.split("%")[0]).is_global
                                              for a in addresses):
            raise FetchError(f"{host} is a private or local address")
        return addresses[0]

    def _once(self, url: str):
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise FetchError("only http and https addresses are allowed")
        port = parts.port or (443 if parts.scheme == "https" else 80)
        if port not in (80, 443) and not self.allow_private:
            raise FetchError("only ports 80 and 443 are allowed")
        ip = self.address(parts.hostname, port)
        if parts.scheme == "https":
            connection = http.client.HTTPSConnection(parts.hostname, port, timeout=TIMEOUT,
                                                     context=ssl.create_default_context())
        else:
            connection = http.client.HTTPConnection(parts.hostname, port, timeout=TIMEOUT)
        # Connect to the address that was checked, not to a fresh lookup.
        connection._create_connection = lambda address, *a, **k: socket.create_connection((ip, port), *a, **k)
        try:
            path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
            connection.request("GET", path, headers={"User-Agent": AGENT, "Accept-Encoding": "identity"})
            response = connection.getresponse()
            body = response.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise FetchError("page is larger than 2 MB")
            return response.status, response.headers, body
        except (OSError, http.client.HTTPException) as exc:
            raise FetchError(f"could not load: {type(exc).__name__}") from exc
        finally:
            connection.close()

    def _follow(self, url: str):
        for _ in range(REDIRECTS + 1):
            status, headers, body = self._once(url)
            if status in (301, 302, 303, 307, 308) and headers.get("Location"):
                url = urljoin(url, headers["Location"])
                continue
            return status, headers, body
        raise FetchError("too many redirects")

    def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        root = f"{parts.scheme}://{parts.netloc}"
        if root not in self.robots:
            rules = RobotFileParser()
            status, _, body = self._follow(root + "/robots.txt")
            if status in (401, 403):
                rules.parse(["User-agent: *", "Disallow: /"])
            else:
                rules.parse(body.decode("utf-8", "replace").splitlines() if status == 200 else [])
            self.robots[root] = rules
        return self.robots[root].can_fetch(AGENT, url)

    def get(self, url: str) -> str:
        if not self.allowed(url):
            raise FetchError("the site's robots rules do not allow this page")
        status, headers, body = self._follow(url)
        if status != 200:
            raise FetchError(f"site returned {status}")
        kind = headers.get_content_type()
        if kind == "application/pdf":
            raise FetchError("PDF pages are not supported")
        return body.decode(headers.get_content_charset() or "utf-8", "replace")
