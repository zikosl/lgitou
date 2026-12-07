"""Shared fixtures. No test uses the real network.

All pages built here are SYNTHETIC (see fixtures/synthetic_channel_page.html).

Database tests run only against a database whose name ends with ``_test`` and
wipe it first. When they may be skipped is decided in
api/lguitou_api/db/testing.py. With REQUIRE_DB=1 they are never skipped.
"""

import http.client
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

import pytest

# Importing config loads the repository .env now, so that the fixture below can
# take its model settings away.
from lguitou_api import config  # noqa: F401
from lguitou_ingest.net import Fetcher, Response

FIXTURES = Path(__file__).with_name("fixtures")
CHANNEL = "synthetic_shop"


@pytest.fixture(autouse=True)
def no_model_of_the_developer(monkeypatch):
    """The .env of this machine never gives a test a provider or a paid key.

    The model clients do not all go through http.client, so the network guard
    below does not stop them.
    """
    for name in (
        "LLM_PROVIDER", "LLM_BUDGET_USD", "GEMINI_API_KEY", "LGUITOU_ANTHROPIC_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(self):
        raise AssertionError("a test tried to open a real connection")

    monkeypatch.setattr(http.client.HTTPSConnection, "connect", refuse)


class FakeTransport:
    """Answers from a table. A list of answers is consumed one by one."""

    def __init__(self):
        self.routes = {}
        self.requests = []
        self.headers = []

    def get(self, url, headers, max_bytes):
        self.requests.append(url)
        self.headers.append(dict(headers))
        if url not in self.routes:
            raise AssertionError(f"unexpected request: {url}")
        answer = self.routes[url]
        if isinstance(answer, list):
            answer = answer.pop(0) if len(answer) > 1 else answer[0]
        if isinstance(answer, Exception):
            raise answer
        return answer

    def page(self, html, *, before=None, channel=CHANNEL):
        url = f"https://t.me/s/{channel}" + (f"?before={before}" if before else "")
        self.routes[url] = Response(
            200, {"content-type": "text/html; charset=utf-8"}, html.encode("utf-8")
        )

    def photo(self, url, data):
        self.routes[url] = Response(200, {"content-type": "image/png"}, data)


class FakeTime:
    def __init__(self):
        self.now = 1000.0
        self.sleeps = []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def transport():
    return FakeTransport()


@pytest.fixture
def fake_time():
    return FakeTime()


@pytest.fixture
def fetcher(transport, fake_time):
    return Fetcher(
        transport, sleep=fake_time.sleep, clock=fake_time.clock, rand=lambda: 0.0
    )


@pytest.fixture
def synthetic_page():
    return (FIXTURES / "synthetic_channel_page.html").read_text(encoding="utf-8")


def _message(message_id, *, text="نص تجريبي", photos=(), when=None, edited=False,
             channel=CHANNEL):
    """One synthetic message. Several photos make an album."""
    when = when or datetime.now(timezone.utc) - timedelta(hours=1)
    link = f"https://t.me/{channel}"
    media = []
    for offset, url in enumerate(photos):
        if len(photos) > 1:
            media.append(
                '<a class="tgme_widget_message_photo_wrap grouped_media_wrap" '
                f'href="{link}/{message_id + offset}?single" '
                f"style=\"background-image:url('{url}')\"></a>"
            )
        else:
            media.append(
                f'<a class="tgme_widget_message_photo_wrap" href="{link}/{message_id}" '
                f"style=\"background-image:url('{url}')\"></a>"
            )
    body = (
        f'<div class="tgme_widget_message_text js-message_text">{escape(text)}</div>'
        if text
        else ""
    )
    return (
        '<div class="tgme_widget_message_wrap">'
        f'<div class="tgme_widget_message" data-post="{channel}/{message_id}">'
        f"{''.join(media)}{body}"
        '<span class="tgme_widget_message_meta">'
        f"{'edited ' if edited else ''}"
        f'<a class="tgme_widget_message_date" href="{link}/{message_id}">'
        f'<time datetime="{when.isoformat()}">x</time></a></span></div></div>'
    )


@pytest.fixture
def message():
    return _message


@pytest.fixture
def build_page():
    def build(*messages):
        return (
            "<!-- SYNTHETIC --><html><body>"
            '<section class="tgme_channel_history">'
            f"{''.join(messages)}</section></body></html>"
        )

    return build


@pytest.fixture
def make_png():
    """A PNG header with the given size; ``salt`` changes the file hash."""

    def make(width=8, height=6, salt=b""):
        return (
            b"\x89PNG\r\n\x1a\n"
            + (13).to_bytes(4, "big")
            + b"IHDR"
            + width.to_bytes(4, "big")
            + height.to_bytes(4, "big")
            + b"\x08\x02\x00\x00\x00"
            + b"\x00\x00\x00\x00"
            + salt
        )

    return make


@pytest.fixture(scope="session")
def test_database() -> str:
    """Return the connection string of the test database, creating it if needed."""
    # Imported here so that tests without a database do not depend on these
    # packages. A broken import fails the database tests: it never skips them.
    # Importing config loads the repository .env file.
    from lguitou_api import config  # noqa: F401
    from lguitou_api.db.testing import ensure_test_database

    return ensure_test_database()


@pytest.fixture
def db_conn(test_database):
    """A freshly migrated test database."""
    import psycopg
    from lguitou_api.db.migrate import migrate
    from lguitou_api.db.testing import CONNECT_TIMEOUT, TEST_SUFFIX

    with psycopg.connect(
        test_database, autocommit=True, connect_timeout=CONNECT_TIMEOUT
    ) as conn:
        # Checked on the live connection, before anything destructive.
        current = conn.execute("SELECT current_database()").fetchone()[0]
        assert current.endswith(TEST_SUFFIX), f"not a test database: {current}"
        conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        conn.execute("CREATE SCHEMA public")
        migrate(conn)
        yield conn
