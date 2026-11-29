"""Test database setup, shared by api/tests and ingest/tests. Not used by the app.

A database test may be skipped in two cases only, both meaning that this machine
has no database to test against:

- nothing is configured (no TEST_DATABASE_URL and no POSTGRES_PASSWORD);
- the server refuses the TCP connection (it is not running).

Everything else fails: wrong password, timeout, unknown host, broken import.
REQUIRE_DB=1 turns the two allowed skips into failures as well.
"""

import os
import socket
from collections.abc import Mapping
from typing import NoReturn

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

TEST_SUFFIX = "_test"
CONNECT_TIMEOUT = 3
# Windows takes about two seconds to report a refused connection.
PROBE_TIMEOUT = 5


def database_required(environ: Mapping[str, str]) -> bool:
    """Any value except empty and 0 counts, so a typo never turns the check off."""
    return environ.get("REQUIRE_DB", "").strip() not in ("", "0")


def unavailable(reason: str, environ: Mapping[str, str]) -> NoReturn:
    """Skip the current test, or fail it when the database is required."""
    if database_required(environ):
        pytest.fail(f"REQUIRE_DB is set: {reason}", pytrace=False)
    pytest.skip(reason)


def target_conninfo(environ: Mapping[str, str]) -> str | None:
    """TEST_DATABASE_URL, else ``lguitou_test`` on the local server, else None.

    DATABASE_URL and POSTGRES_HOST are deliberately ignored.
    """
    explicit = environ.get("TEST_DATABASE_URL")
    if explicit:
        return explicit
    password = environ.get("POSTGRES_PASSWORD")
    if not password:
        return None
    return make_conninfo(
        host="127.0.0.1",
        port=environ.get("POSTGRES_PORT") or "5432",
        user=environ.get("POSTGRES_USER") or "lguitou",
        password=password,
        dbname="lguitou" + TEST_SUFFIX,
    )


def connection_refused(conninfo: str) -> bool:
    """True only when the server's TCP port actively refuses the connection.

    The socket is asked directly because the text of libpq errors depends on the
    system language. A target without a single TCP host is never "refused".
    """
    params = conninfo_to_dict(conninfo)
    host = params.get("hostaddr") or params.get("host")
    if not host:
        return False
    try:
        port = int(params.get("port") or 5432)
        socket.create_connection((host, port), timeout=PROBE_TIMEOUT).close()
    except ConnectionRefusedError:
        return True
    except (OSError, ValueError):
        return False
    return False


def _connect(conninfo: str) -> psycopg.Connection:
    return psycopg.connect(conninfo, autocommit=True, connect_timeout=CONNECT_TIMEOUT)


def ensure_test_database(environ: Mapping[str, str] = os.environ) -> str:
    """Return the connection string of the test database, creating it if needed."""
    conninfo = target_conninfo(environ)
    if conninfo is None:
        unavailable(
            "no test database: set POSTGRES_PASSWORD or TEST_DATABASE_URL", environ
        )
    name = conninfo_to_dict(conninfo).get("dbname") or ""
    if not name.endswith(TEST_SUFFIX):
        pytest.fail(f"refusing to run: the test database name must end with {TEST_SUFFIX}")

    try:
        _connect(conninfo).close()
        return conninfo
    except psycopg.OperationalError as error:
        if connection_refused(conninfo):
            unavailable(f"PostgreSQL is not running: {error}", environ)
        first_error = error

    # The server is there. The only problem repaired here is a missing database.
    try:
        server = _connect(make_conninfo(conninfo, dbname="postgres"))
    except psycopg.OperationalError:
        raise first_error
    with server:
        exists = server.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (name,)
        ).fetchone()
        if exists:
            raise first_error
        server.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    return conninfo
