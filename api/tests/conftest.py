"""Database fixtures.

Tests that use them run only against a database whose name ends with ``_test``,
and every such test starts by wiping it. When they may be skipped is decided in
lguitou_api/db/testing.py. With REQUIRE_DB=1 they are never skipped.

The target is TEST_DATABASE_URL, or else ``lguitou_test`` on the local server
described by the POSTGRES_* variables. DATABASE_URL and POSTGRES_HOST are
deliberately ignored.
"""

import psycopg
import pytest

# Importing config loads the repository .env file.
from lguitou_api import config  # noqa: F401
from lguitou_api.db.migrate import migrate
from lguitou_api.db.seed import seed
from lguitou_api.db.testing import CONNECT_TIMEOUT, TEST_SUFFIX, ensure_test_database


@pytest.fixture(autouse=True)
def accounts_off(monkeypatch):
    """No login unless a test asks for it, whatever the developer's .env says."""
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("ACCOUNTS", "off")
    for name in (
        "OTP_DEV_PRINT", "AUTH_HMAC_KEY", "ALLOWED_ORIGINS", "SMTP_HOST", "SMTP_FROM",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(scope="session")
def test_database() -> str:
    """Return the connection string of the test database, creating it if needed."""
    return ensure_test_database()


@pytest.fixture
def connect(test_database):
    """Open extra connections to the test database; they close after the test."""
    opened = []

    def _open() -> psycopg.Connection:
        conn = psycopg.connect(
            test_database, autocommit=True, connect_timeout=CONNECT_TIMEOUT
        )
        opened.append(conn)
        # Checked on the live connection, before anything destructive.
        current = conn.execute("SELECT current_database()").fetchone()[0]
        assert current.endswith(TEST_SUFFIX), f"not a test database: {current}"
        return conn

    yield _open
    for conn in opened:
        conn.close()


@pytest.fixture
def empty_db(connect) -> psycopg.Connection:
    conn = connect()
    conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
    conn.execute("CREATE SCHEMA public")
    return conn


@pytest.fixture
def db(empty_db) -> psycopg.Connection:
    """A freshly migrated and seeded database."""
    migrate(empty_db)
    seed(empty_db)
    return empty_db
