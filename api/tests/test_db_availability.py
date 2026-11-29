"""When database tests may be skipped (lguitou_api/db/testing.py).

None of these tests needs PostgreSQL.
"""

import socket
import socketserver
import struct
import threading
from pathlib import Path

import psycopg
import pytest

from lguitou_api.db import testing

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIGURED = {"POSTGRES_PASSWORD": "secret123"}
REQUIRED = {"REQUIRE_DB": "1"}
SKIPPED = pytest.skip.Exception
FAILED = pytest.fail.Exception


def outcome(call):
    """What ``call`` raised.

    A skip must be caught here: left alone, it would mark the test that checks
    for a failure as skipped, and the run would stay green.
    """
    try:
        call()
    except (SKIPPED, FAILED, Exception) as raised:
        return raised
    return None


def refuse_to_connect(conninfo):
    raise psycopg.OperationalError("cannot connect")


def probe_raises(monkeypatch, error):
    def create_connection(address, timeout):
        raise error

    monkeypatch.setattr(testing.socket, "create_connection", create_connection)


@pytest.mark.parametrize("value", [None, "", "0", " 0 "])
def test_database_is_optional_by_default(value):
    environ = {} if value is None else {"REQUIRE_DB": value}

    assert not testing.database_required(environ)


@pytest.mark.parametrize("value", ["1", " 1 ", "true", "yes"])
def test_database_can_be_required(value):
    assert testing.database_required({"REQUIRE_DB": value})


def test_nothing_configured_means_no_target():
    assert testing.target_conninfo({}) is None
    assert testing.target_conninfo({"POSTGRES_PASSWORD": ""}) is None


def test_default_target_is_the_local_test_database():
    environ = {**CONFIGURED, "POSTGRES_HOST": "elsewhere", "POSTGRES_PORT": "6000",
               "DATABASE_URL": "postgresql://bob@elsewhere/real"}

    params = psycopg.conninfo.conninfo_to_dict(testing.target_conninfo(environ))

    assert params["host"] == "127.0.0.1"
    assert params["port"] == "6000"
    assert params["dbname"] == "lguitou_test"


def test_explicit_test_url_wins():
    url = "postgresql://bob@elsewhere/other_test"

    assert testing.target_conninfo({**CONFIGURED, "TEST_DATABASE_URL": url}) == url


def test_no_database_configured_skips():
    assert isinstance(outcome(lambda: testing.ensure_test_database({})), SKIPPED)


def test_no_database_configured_fails_when_required():
    raised = outcome(lambda: testing.ensure_test_database(REQUIRED))

    assert isinstance(raised, FAILED)
    assert "POSTGRES_PASSWORD" in str(raised)


@pytest.mark.parametrize("extra, expected", [({}, SKIPPED), (REQUIRED, FAILED)])
def test_refused_connection(monkeypatch, extra, expected):
    monkeypatch.setattr(testing, "_connect", refuse_to_connect)
    probe_raises(monkeypatch, ConnectionRefusedError())

    raised = outcome(lambda: testing.ensure_test_database({**CONFIGURED, **extra}))

    assert isinstance(raised, expected)


@pytest.mark.parametrize(
    "error",
    [TimeoutError(), socket.gaierror("unknown host"), OSError("network is down")],
)
def test_other_network_problems_fail(monkeypatch, error):
    monkeypatch.setattr(testing, "_connect", refuse_to_connect)
    probe_raises(monkeypatch, error)

    raised = outcome(lambda: testing.ensure_test_database(CONFIGURED))

    assert isinstance(raised, psycopg.OperationalError)


@pytest.mark.parametrize(
    "conninfo", ["dbname=x_test", "host=127.0.0.1 port=abc dbname=x_test"]
)
def test_unclear_target_is_not_called_refused(conninfo):
    assert not testing.connection_refused(conninfo)


def test_probe_tells_a_listening_port_from_a_closed_one():
    with socket.socket() as server:
        # Bound but not listening: the port stays ours and refuses connections.
        server.bind(("127.0.0.1", 0))
        conninfo = f"host=127.0.0.1 port={server.getsockname()[1]}"
        assert testing.connection_refused(conninfo)

        server.listen()
        assert not testing.connection_refused(conninfo)


class RejectPassword(socketserver.BaseRequestHandler):
    """Answers a PostgreSQL startup message with "password authentication failed"."""

    def handle(self):
        if not self.request.recv(1024):
            return  # the TCP probe connects and leaves
        fields = (
            b"SFATAL\x00VFATAL\x00C28P01\x00"
            b"Mpassword authentication failed\x00\x00"
        )
        self.request.sendall(b"E" + struct.pack("!I", len(fields) + 4) + fields)


@pytest.fixture
def rejecting_server():
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), RejectPassword) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        yield server.server_address[1]
        server.shutdown()
        thread.join()


@pytest.mark.parametrize("extra", [{}, REQUIRED])
def test_wrong_password_fails(rejecting_server, extra):
    url = (
        f"postgresql://lguitou:wrong@127.0.0.1:{rejecting_server}/lguitou_test"
        "?sslmode=disable&gssencmode=disable"
    )

    raised = outcome(
        lambda: testing.ensure_test_database({"TEST_DATABASE_URL": url, **extra})
    )

    assert isinstance(raised, psycopg.OperationalError)
    assert "password authentication failed" in str(raised)


def test_refuses_a_database_not_named_for_tests():
    environ = {"TEST_DATABASE_URL": "postgresql://bob@127.0.0.1/lguitou"}

    raised = outcome(lambda: testing.ensure_test_database(environ))

    assert isinstance(raised, FAILED)
    assert "_test" in str(raised)


class FakeServer:
    """Stands for a connection to the maintenance database."""

    def __init__(self, database_exists):
        self.database_exists = database_exists
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, statement, params=None):
        self.statements.append(statement)
        return self

    def fetchone(self):
        return (1,) if self.database_exists else None


def only_the_server_connects(monkeypatch, server):
    def connect(conninfo):
        if psycopg.conninfo.conninfo_to_dict(conninfo)["dbname"] == "postgres":
            return server
        raise psycopg.OperationalError("cannot connect to the test database")

    monkeypatch.setattr(testing, "_connect", connect)
    monkeypatch.setattr(testing, "connection_refused", lambda conninfo: False)


def test_creates_a_missing_database(monkeypatch):
    server = FakeServer(database_exists=False)
    only_the_server_connects(monkeypatch, server)

    conninfo = testing.ensure_test_database(CONFIGURED)

    assert conninfo == testing.target_conninfo(CONFIGURED)
    assert len(server.statements) == 2


def test_existing_database_that_rejects_us_fails(monkeypatch):
    server = FakeServer(database_exists=True)
    only_the_server_connects(monkeypatch, server)

    raised = outcome(lambda: testing.ensure_test_database(CONFIGURED))

    assert isinstance(raised, psycopg.OperationalError)
    assert len(server.statements) == 1


@pytest.mark.parametrize("package", ["api", "ingest"])
def test_conftest_cannot_skip_on_its_own(package):
    source = (REPO_ROOT / package / "tests" / "conftest.py").read_text(encoding="utf-8")

    assert "ensure_test_database" in source
    assert "importorskip" not in source
    assert "pytest.skip" not in source
