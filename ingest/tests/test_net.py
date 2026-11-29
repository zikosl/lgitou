import http.client

import pytest

from lguitou_ingest import net
from lguitou_ingest.net import MEDIA, PAGE, Response

PAGE_URL = "https://t.me/s/synthetic_shop"
MEDIA_URL = "https://cdn4.telesco.pe/file/synthetic.jpg"


@pytest.mark.parametrize(
    "url, kind",
    [
        (PAGE_URL, PAGE),
        (MEDIA_URL, MEDIA),
        ("https://cdn1.cdn-telegram.org/file/a.jpg", MEDIA),
        ("https://cdn1.telegram-cdn.org:443/file/a.jpg", MEDIA),
    ],
)
def test_allowed_urls(url, kind):
    net.check_url(url, kind)


@pytest.mark.parametrize(
    "url, kind",
    [
        ("http://t.me/s/synthetic_shop", PAGE),
        ("file:///etc/passwd", MEDIA),
        ("https://t.me.evil.test/s/x", PAGE),
        ("https://evil.test/s/x", PAGE),
        (MEDIA_URL, PAGE),
        (PAGE_URL, MEDIA),
        ("https://eviltelesco.pe/a.jpg", MEDIA),
        ("https://telesco.pe.evil.test/a.jpg", MEDIA),
        ("https://127.0.0.1/a.jpg", MEDIA),
        ("https://user:pass@t.me/s/x", PAGE),
        ("https://t.me@evil.test/s/x", PAGE),
        ("https://t.me:8443/s/x", PAGE),
        ("https://t.me:abc/s/x", PAGE),
        ("https://evil.test\\@t.me/s/x", PAGE),
        ("https://t.me/s/x y", PAGE),
        ("https://t.me/s/x\r\nHost: evil.test", PAGE),
        ("https://[t.me/s/x", PAGE),
    ],
)
def test_refused_urls(url, kind):
    with pytest.raises(net.UnsafeURL):
        net.check_url(url, kind)


def test_refused_url_is_never_requested(transport, fetcher):
    with pytest.raises(net.UnsafeURL):
        fetcher.get("https://evil.test/a.jpg", MEDIA)
    assert transport.requests == []


def test_headers_are_generic(transport, fetcher):
    transport.routes[PAGE_URL] = Response(200, {}, b"ok")

    fetcher.get(PAGE_URL, PAGE)

    assert set(transport.headers[0]) == {"User-Agent", "Accept", "Accept-Language"}
    assert transport.headers[0]["User-Agent"] == net.USER_AGENT
    assert "@" not in net.USER_AGENT and "lguitou" not in net.USER_AGENT.lower()


def test_requests_are_paced(transport, fetcher, fake_time):
    transport.routes[PAGE_URL] = Response(200, {}, b"ok")

    fetcher.get(PAGE_URL, PAGE)
    fetcher.get(PAGE_URL, PAGE)
    fetcher.get(PAGE_URL, PAGE)

    assert fake_time.sleeps == [3.0, 3.0]


@pytest.mark.parametrize(
    "location",
    ["https://evil.test/a.jpg", "http://cdn4.telesco.pe/a.jpg", "//evil.test/a.jpg"],
)
def test_redirect_target_is_checked(transport, fetcher, location):
    transport.routes[MEDIA_URL] = Response(302, {"location": location})

    with pytest.raises(net.UnsafeURL):
        fetcher.get(MEDIA_URL, MEDIA)
    assert transport.requests == [MEDIA_URL]


def test_allowed_redirect_is_followed(transport, fetcher):
    other = "https://cdn5.telesco.pe/file/moved.jpg"
    transport.routes[MEDIA_URL] = Response(302, {"location": other})
    transport.routes[other] = Response(200, {}, b"data")

    assert fetcher.get(MEDIA_URL, MEDIA).body == b"data"


def test_redirect_loop_stops(transport, fetcher):
    transport.routes[MEDIA_URL] = Response(302, {"location": MEDIA_URL})

    with pytest.raises(net.RedirectRefused):
        fetcher.get(MEDIA_URL, MEDIA)
    assert len(transport.requests) == net.MAX_REDIRECTS + 1


def test_short_429_waits_and_retries(transport, fetcher, fake_time):
    transport.routes[PAGE_URL] = [
        Response(429, {"retry-after": "40"}),
        Response(200, {}, b"ok"),
    ]

    assert fetcher.get(PAGE_URL, PAGE).body == b"ok"
    assert fake_time.sleeps[0] == 41


def test_long_429_stops_the_run(transport, fetcher, fake_time, caplog):
    transport.routes[PAGE_URL] = Response(429, {"retry-after": "3600"})

    with pytest.raises(net.RateLimited) as caught:
        fetcher.get(PAGE_URL, PAGE)

    assert caught.value.retry_after == 3600
    assert fake_time.sleeps == []
    assert "FLOOD" in caplog.text


def test_repeated_429_gives_up(transport, fetcher):
    transport.routes[PAGE_URL] = Response(429, {})

    with pytest.raises(net.RateLimited):
        fetcher.get(PAGE_URL, PAGE)
    assert len(transport.requests) <= 4


def test_server_errors_back_off(transport, fetcher):
    transport.routes[PAGE_URL] = Response(502, {})

    with pytest.raises(net.HTTPStatusError):
        fetcher.get(PAGE_URL, PAGE)
    assert len(transport.requests) == 4


def test_network_errors_are_retried(transport, fetcher):
    transport.routes[PAGE_URL] = [
        net.TransportError("timeout"),
        Response(200, {}, b"ok"),
    ]

    assert fetcher.get(PAGE_URL, PAGE).body == b"ok"


def test_not_found_is_not_retried(transport, fetcher):
    transport.routes[PAGE_URL] = Response(404, {})

    with pytest.raises(net.HTTPStatusError):
        fetcher.get(PAGE_URL, PAGE)
    assert len(transport.requests) == 1


def test_retry_after_formats():
    assert net.parse_retry_after("12") == 12
    assert net.parse_retry_after("Wed, 21 Oct 2015 07:28:00 GMT") == 0
    assert net.parse_retry_after("soon") is None
    assert net.parse_retry_after(None) is None


class _FakeResponse:
    def __init__(self, status, headers, chunks):
        self.status = status
        self._headers = headers
        self._chunks = list(chunks)

    def getheaders(self):
        return list(self._headers.items())

    def read1(self, size):
        return self._chunks.pop(0) if self._chunks else b""


def _connection(monkeypatch, response):
    class FakeConnection:
        def __init__(self, host, port, timeout, context):
            assert port == 443 and timeout > 0

        def request(self, method, target, headers):
            assert method == "GET"

        def getresponse(self):
            return response

        def close(self):
            pass

    monkeypatch.setattr(http.client, "HTTPSConnection", FakeConnection)


def test_transport_reads_a_body(monkeypatch):
    _connection(monkeypatch, _FakeResponse(200, {"Content-Length": "4"}, [b"ab", b"cd"]))

    assert net.HttpsTransport().get(MEDIA_URL, {}, 10).body == b"abcd"


@pytest.mark.parametrize(
    "headers, chunks, error",
    [
        ({"Content-Length": "999"}, [], net.TooLarge),
        ({}, [b"x" * 8, b"x" * 8], net.TooLarge),
        ({"Content-Length": "9"}, [b"abc"], net.TransportError),
        ({"Content-Encoding": "gzip"}, [b"abc"], net.NetError),
    ],
)
def test_transport_limits(monkeypatch, headers, chunks, error):
    _connection(monkeypatch, _FakeResponse(200, headers, chunks))

    with pytest.raises(error):
        net.HttpsTransport().get(MEDIA_URL, {}, 10)
