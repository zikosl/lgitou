"""Least-privilege roles of the services (lguitou_api.db.roles). SYNTHETIC."""

from contextlib import contextmanager

import psycopg
import pytest
from psycopg import sql

from lguitou_api.db import roles
from lguitou_api.storage import LocalStorage
from lguitou_ingest import retention


@contextmanager
def acting_as(conn, role):
    conn.execute(sql.SQL("SET ROLE {}").format(sql.Identifier(role)))
    try:
        yield conn
    finally:
        conn.execute("RESET ROLE")


@pytest.fixture
def ready(db_conn):
    roles.apply(db_conn)
    roles.apply(db_conn)  # a second deploy changes nothing and does not fail
    return db_conn


FORBIDDEN = (
    "CREATE TABLE intruder (id int)",
    "DROP TABLE users",
    "ALTER TABLE users ADD COLUMN intruder text",
    "TRUNCATE searches",
    "UPDATE subscriptions SET extension_days = 100",
    "INSERT INTO subscription_members VALUES (1, 1, 1, 1)",
    "UPDATE plan_prices SET price_dzd = 1",
    "DELETE FROM plan_entitlements",
    "UPDATE burst_limits SET max_hits = 1000000",
    "ALTER TABLE channels DISABLE TRIGGER ALL",
)


@pytest.mark.parametrize("role", [roles.API, roles.WORKER])
@pytest.mark.parametrize("statement", FORBIDDEN)
def test_no_service_changes_the_rules(ready, role, statement):
    with acting_as(ready, role):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            ready.execute(statement)


@pytest.mark.parametrize(
    ("role", "statement"),
    [
        (roles.API, "DELETE FROM offers"),
        (roles.API, "UPDATE channels SET status = 'removed'"),
        (roles.API, "DELETE FROM raw_posts"),
        (roles.WORKER, "INSERT INTO users (email) VALUES ('x@example.test')"),
        (roles.WORKER, "SELECT * FROM telegram_links"),
        (roles.WORKER, "UPDATE usage_counters SET week_count = 0"),
    ],
)
def test_each_service_keeps_to_its_work(ready, role, statement):
    with acting_as(ready, role):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            ready.execute(statement)


def test_the_worker_can_purge_and_remove_a_channel(ready, tmp_path):
    channel = ready.execute(
        "INSERT INTO channels (username) VALUES ('demo_channel') RETURNING id"
    ).fetchone()[0]
    with acting_as(ready, roles.WORKER):
        retention.purge_old_posts(ready, LocalStorage(tmp_path))
        retention.purge_account_data(ready)
        ready.execute(
            "UPDATE channels SET status = 'removed' WHERE id = %s", (channel,)
        )


def test_every_table_listed_exists(ready):
    tables = {
        row[0]
        for row in ready.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
        )
    }
    for role in (roles.API, roles.WORKER):
        assert set(roles.WRITES[role]) | set(roles.HIDDEN[role]) <= tables
