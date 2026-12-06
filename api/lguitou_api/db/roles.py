"""Least-privilege database roles of the running services.

    python -m lguitou_api.db.roles        (as the owner role, after migrate)

lguitou_api serves the web (and the alerts bot); lguitou_worker collects, reads
and indexes posts. Neither owns anything, creates or alters a table, truncates,
or writes plans, prices, subscriptions or burst limits: those change only through
the owner (migrations, seed, accounts.admin).

A role may log in once its password is given (API_DB_PASSWORD,
WORKER_DB_PASSWORD). Grants are rebuilt from scratch on every run. A new table is
read-only for both until it is listed here.
"""

import os
import sys

import psycopg
from psycopg import sql

from lguitou_api.config import database_url

API = "lguitou_api"
WORKER = "lguitou_worker"
ALL = ("INSERT", "UPDATE", "DELETE")

# Tables each service writes. Everything else is SELECT only.
WRITES: dict[str, dict[str, tuple[str, ...]]] = {
    API: {
        table: ALL
        for table in (
            "users", "devices", "sessions", "otp_codes", "trial_claims",
            "usage_counters", "searches", "events", "reports", "saved_offers",
            "alerts", "alert_events", "telegram_links", "telegram_link_tokens",
        )
    },
    WORKER: {
        **{
            table: ALL
            for table in (
                "channels", "raw_posts", "offers", "offer_images", "products",
                "llm_usage",
            )
        },
        # Retention of what is kept about people, and a removed channel leaving
        # the saved lists (a trigger running with the worker's rights).
        "searches": ("DELETE",),
        "otp_codes": ("DELETE",),
        "sessions": ("DELETE",),
        "trial_claims": ("DELETE",),
        "events": ("DELETE",),
        "saved_offers": ("DELETE",),
    },
}

# The worker has no business reading these.
HIDDEN: dict[str, tuple[str, ...]] = {
    API: (),
    WORKER: ("telegram_links", "telegram_link_tokens"),
}

PASSWORDS = {API: "API_DB_PASSWORD", WORKER: "WORKER_DB_PASSWORD"}


def apply(conn: psycopg.Connection, passwords: dict[str, str] | None = None) -> None:
    """Create the roles if needed and set exactly the grants above."""
    passwords = passwords or {}
    with conn.transaction():
        # Two deploys or test runs never build the same role at once.
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('lguitou_roles'))")
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        for role, writes in WRITES.items():
            name = sql.Identifier(role)
            if not conn.execute(
                "SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)
            ).fetchone():
                conn.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(name))
            if passwords.get(role):
                conn.execute(
                    sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(
                        name, sql.Literal(passwords[role])
                    )
                )
            for statement in (
                "REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {}",
                "GRANT USAGE ON SCHEMA public TO {}",
                "GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}",
                "GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {}",
            ):
                conn.execute(sql.SQL(statement).format(name))
            for table, rights in writes.items():
                conn.execute(
                    sql.SQL("GRANT {} ON {} TO {}").format(
                        sql.SQL(", ").join(map(sql.SQL, rights)),
                        sql.Identifier(table),
                        name,
                    )
                )
            for table in HIDDEN[role]:
                conn.execute(
                    sql.SQL("REVOKE ALL ON {} FROM {}").format(
                        sql.Identifier(table), name
                    )
                )


def main() -> int:
    passwords = {
        role: os.environ.get(variable, "").strip()
        for role, variable in PASSWORDS.items()
    }
    missing = [PASSWORDS[role] for role, value in passwords.items() if not value]
    if missing:
        print(f"roles: set {', '.join(missing)}", file=sys.stderr)
        return 1
    try:
        with psycopg.connect(
            database_url(), autocommit=True, connect_timeout=10
        ) as conn:
            apply(conn, passwords)
    except (psycopg.Error, RuntimeError) as error:
        # The statement holds a password: only the kind of error is printed.
        print(f"roles: failed ({type(error).__name__})", file=sys.stderr)
        return 1
    print(f"roles: {API} and {WORKER} ready")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
