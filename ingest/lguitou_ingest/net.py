"""HTTPS access limited to t.me pages and Telegram CDN files.

Every request, including each redirect hop, is checked against an allow list,
paced, size capped and time limited. HTTP 429 is Telegram asking us to slow
down: it is honoured, logged as FLOOD, and ends the run when the wait is long.
"""

import http.client
import logging
import random
import ssl
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Protocol
from urllib.parse import urljoin, urlsplit

log = logging.getLogger(__name__)

PAGE = "page"
MEDIA = "media"

PAGE_HOST = "t.me"
# Telegram file hosts, from memory: to be confirmed on a real page (--dry-run).
MEDIA_DOMAINS = ("telesco.pe", "cdn-telegram.org", "telegram-cdn.org")

# Generic on purpose: no project name, no contact, no personal data.
USER_AGENT = "generic-page-reader/0.1"

MAX_BYTES = {PAGE: 3 * 1024 * 1024, MEDIA: 10 * 1024 * 1024}
SOCKET_TIMEOUT = 20.0
MAX_SECONDS = 60.0
MAX_REDIRECTS = 3
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})


class NetError(Exception):
    """A request failed. Other requests may still work."""


class UnsafeURL(NetError):
    """The address is outside what the collector may contact."""


class TooLarge(NetError):
    """The response is bigger than the size cap."""


class TransportError(NetError):
    """Connection, TLS, timeout or truncated response. Worth retrying."""


class HTTPStatusError(NetError):
    def __init__(self, status: int, url: str):
        super().__init__(f"HTTP {status} for {url}")
        self.status = status


class RedirectRefused(NetError):
    def __init__(self, location: str):
        super().__init__(f"redirect refused: {location}")
        self.location = location


class RateLimited(Exception):
    """Telegram asks for a long pause. The whole run must stop.

    Not a NetError, so that per-channel and per-photo handlers never swallow it.
    """

    def __init__(self, retry_after: float):
        super().__init__(f"rate limited, wait at least {retry_after:.0f} s")
        self.retry_after = retry_after


@dataclass(frozen=True)
class Response:
    status: int
    # Header names in lower case.
    headers: Mapping[str, str]
    # Empty unless the status is 200.
    body: bytes = b""


class Transport(Protocol):
    def get(
        self, url: str, headers: Mapping[str, str], max_bytes: int
    ) -> Response:
        """Perform one GET without following redirects."""


def is_media_host(host: str) -> bool:
    return any(host == d or host.endswith("." + d) for d in MEDIA_DOMAINS)


def check_url(url: str, kind: str) -> None:
    """Raise UnsafeURL unless ``url`` is an allowed https address for ``kind``."""
    # urlsplit silently drops some of these characters, so look first.
    if any(not "!" <= char <= "~" or char == "\\" for char in url):
        raise UnsafeURL(f"forbidden character in URL: {url!r}")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as error:
        raise UnsafeURL(f"malformed URL: {url!r}") from error
    if parts.scheme != "https":
        raise UnsafeURL(f"only https is allowed: {url}")
    if parts.username is not None or parts.password is not None:
        raise UnsafeURL(f"credentials in URL: {url}")
    if port not in (None, 443):
        raise UnsafeURL(f"unexpected port: {url}")
    host = parts.hostname or ""
    if kind == PAGE:
        allowed = host == PAGE_HOST
    elif kind == MEDIA:
        allowed = is_media_host(host)
    else:
        raise ValueError(f"unknown request kind: {kind}")
    if not allowed:
        raise UnsafeURL(f"host not allowed for a {kind} request: {host!r}")


class HttpsTransport:
    """Real network access with the standard library. Ignores proxy variables."""

    def get(
        self, url: str, headers: Mapping[str, str], max_bytes: int
    ) -> Response:
        parts = urlsplit(url)
        target = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        started = time.monotonic()
        connection = http.client.HTTPSConnection(
            parts.hostname,
            443,
            timeout=SOCKET_TIMEOUT,
            context=ssl.create_default_context(),
        )
        try:
            connection.request("GET", target, headers=dict(headers))
            response = connection.getresponse()
            received = {name.lower(): value for name, value in response.getheaders()}
            if response.status != 200:
                return Response(response.status, received)

            if received.get("content-encoding", "identity").lower() != "identity":
                raise NetError(f"unrequested content encoding from {url}")
            declared = received.get("content-length", "")
            length = int(declared) if declared.isdecimal() else None
            if length is not None and length > max_bytes:
                raise TooLarge(f"{length} bytes announced, cap {max_bytes}: {url}")

            body = bytearray()
            while chunk := response.read1(65536):
                body += chunk
                if len(body) > max_bytes:
                    raise TooLarge(f"more than {max_bytes} bytes: {url}")
                if time.monotonic() - started > MAX_SECONDS:
                    raise TransportError(f"slower than {MAX_SECONDS:.0f} s: {url}")
            if length is not None and len(body) < length:
                raise TransportError(f"truncated response: {url}")
            return Response(200, received, bytes(body))
        except (OSError, http.client.HTTPException) as error:
            raise TransportError(f"{type(error).__name__}: {error} ({url})") from error
        finally:
            connection.close()


def parse_retry_after(value: str | None) -> float | None:
    """Read a Retry-After header: seconds or an HTTP date."""
    if not value:
        return None
    value = value.strip()
    if value.isascii() and value.isdecimal():
        return float(value)
    try:
        when = parsedate_to_datetime(value)
        return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return None


class Fetcher:
    """Single-threaded, polite client: one request at a time, with pauses."""

    def __init__(
        self,
        transport: Transport | None = None,
        *,
        page_interval: float = 3.0,
        media_interval: float = 1.0,
        jitter: float = 1.0,
        max_retries: int = 3,
        max_wait: float = 120.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        rand: Callable[[], float] = random.random,
    ):
        self._transport = transport or HttpsTransport()
        self._intervals = {PAGE: page_interval, MEDIA: media_interval}
        self._jitter = jitter
        self._max_retries = max_retries
        self._max_wait = max_wait
        self._sleep = sleep
        self._clock = clock
        self._rand = rand
        self._last: float | None = None
        # Doubled after each 429, for the rest of the run.
        self._slowdown = 1.0

    def _pace(self, kind: str) -> None:
        if self._last is None:
            return
        pause = self._intervals[kind] * self._slowdown + self._jitter * self._rand()
        wait = self._last + pause - self._clock()
        if wait > 0:
            self._sleep(wait)

    def get(
        self,
        url: str,
        kind: str,
        allow_redirect: Callable[[str], bool] | None = None,
    ) -> Response:
        """Return a 200 response, or raise NetError or RateLimited."""
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "text/html" if kind == PAGE else "image/*",
            "Accept-Language": "en",
        }
        redirects = 0
        attempt = 0
        while True:
            check_url(url, kind)
            self._pace(kind)
            try:
                response = self._transport.get(url, headers, MAX_BYTES[kind])
            except TransportError as error:
                if attempt >= self._max_retries:
                    raise
                log.warning("retry after network error: %s", error)
                self._sleep(2.0 * 2**attempt)
                attempt += 1
                continue
            finally:
                self._last = self._clock()

            status = response.status
            if status == 200:
                if len(response.body) > MAX_BYTES[kind]:
                    raise TooLarge(f"more than {MAX_BYTES[kind]} bytes: {url}")
                return response

            if status in REDIRECT_STATUSES:
                location = response.headers.get("location")
                if not location:
                    raise HTTPStatusError(status, url)
                try:
                    target = urljoin(url, location)
                except ValueError as error:
                    raise UnsafeURL(f"malformed redirect: {location!r}") from error
                check_url(target, kind)
                if allow_redirect is not None and not allow_redirect(target):
                    raise RedirectRefused(target)
                redirects += 1
                if redirects > MAX_REDIRECTS:
                    raise RedirectRefused(target)
                url = target
                continue

            retry_after = parse_retry_after(response.headers.get("retry-after"))
            if status == 429:
                delay = retry_after if retry_after is not None else 30.0 * 2**attempt
                log.warning("FLOOD: HTTP 429, asked to wait %.0f s (%s)", delay, url)
                self._slowdown *= 2
                if delay > self._max_wait or attempt >= self._max_retries:
                    log.error("FLOOD: stopping the run (%s)", url)
                    raise RateLimited(delay)
                self._sleep(delay + 1)
                attempt += 1
                continue

            if status >= 500:
                delay = max(retry_after or 0.0, 2.0 * 2**attempt)
                if delay > self._max_wait or attempt >= self._max_retries:
                    raise HTTPStatusError(status, url)
                log.warning("retry after HTTP %s (%s)", status, url)
                self._sleep(delay)
                attempt += 1
                continue

            raise HTTPStatusError(status, url)
