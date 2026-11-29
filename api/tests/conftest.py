"""Database fixtures.

Tests that use them run only against a database whose name ends with ``_test``,
and every such test starts by wiping it. They are skipped when no PostgreSQL
server answers.

The target is TEST_DATABASE_URL, or else ``lguitou_test`` on the local server
described by the POSTGRES_* variables. DATABASE_URL and POSTGRES_HOST are
deliberately ignored.
"""

import os

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

# Importing config loads the repository .env file.
from lguitou_api import config  # noqa: F401
from lguitou_api.db.migrate import migrate
from lguitou_api.db.seed import seed

TEST_SUFFIX = "_test"


def _target() -> str:
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        return explicit
    password = os.environ.get("POSTGRES_PASSWORD")
    if not password:
        pytest.skip("no test database: set POSTGRES_PASSWORD or TEST_DATABASE_URL")
    return make_conninfo(
        host="127.0.0.1",
        port=os.environ.get("POSTGRES_PORT") or "5432",
        user=os.environ.get("POSTGRES_USER") or "lguitou",
        password=password,
        dbname="lguitou" + TEST_SUFFIX,
    )


def _connect(conninfo: str) -> psycopg.Connection:
    return psycopg.connect(conninfo, autocommit=True, connect_timeout=3)


@pytest.fixture(scope="session")
def test_database() -> str:
    """Return the connection string of the test database, creating it if needed."""
    conninfo = _target()
    name = conninfo_to_dict(conninfo).get("dbname") or ""
    if not name.endswith(TEST_SUFFIX):
        pytest.fail(f"refusing to run: the test database name must end with {TEST_SUFFIX}")

    try:
        _connect(conninfo).close()
        return conninfo
    except psycopg.OperationalError as error:
        first_error = error

    try:
        server = _connect(make_conninfo(conninfo, dbname="postgres"))
    except psycopg.OperationalError:
        pytest.skip(f"PostgreSQL is not reachable: {first_error}")
    with server:
        exists = server.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (name,)
        ).fetchone()
        if exists:
            raise first_error
        server.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    return conninfo


@pytest.fixture
def connect(test_database):
    """Open extra connections to the test database; they close after the test."""
    opened = []

    def _open() -> psycopg.Connection:
        conn = _connect(test_database)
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
