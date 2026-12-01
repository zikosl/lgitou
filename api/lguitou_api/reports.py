"""Reports of offers sent with the "report" button.

    python -m lguitou_api.reports                  list the open reports
    python -m lguitou_api.reports --handled 3 4    close them after acting
    python -m lguitou_api.reports --dismissed 5    close them without action

A report hides nothing by itself: a person reads it and decides.
"""

import argparse
import sys
from dataclasses import dataclass
from datetime import datetime

import psycopg

from lguitou_api.config import database_url

REASONS = ("price", "sold_out", "wrong_info", "scam", "removal", "other")
MAX_NOTE = 500
# No account yet, so no limit per person: these keep the table from being flooded.
MAX_OPEN_PER_OFFER = 20
MAX_PER_HOUR = 100
# One report at a time is counted and written, so the limits hold.
_LOCK_KEY = 5_302_114_870_992_340_017


class OfferNotFound(Exception):
    """Unknown offer, or one that is no longer shown."""


class TooManyReports(Exception):
    """A limit is reached: nothing was written."""


def clean_note(note: str | None) -> str | None:
    """Plain text without control characters, None when there is nothing."""
    if note is None:
        return None
    text = "".join(c if c.isprintable() or c == "\n" else " " for c in note).strip()
    return text[:MAX_NOTE] or None


def add_report(
    conn: psycopg.Connection,
    offer_id: int,
    channel_id: int,
    post_url: str,
    reason: str,
    note: str | None,
) -> None:
    """Write one report of a shown offer. ``conn`` autocommits."""
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK_KEY,))
        recent, open_here = conn.execute(
            "SELECT count(*) FILTER (WHERE created_at > now() - interval '1 hour'), "
            "count(*) FILTER (WHERE offer_id = %s AND status = 'open') FROM reports "
            "WHERE offer_id = %s OR created_at > now() - interval '1 hour'",
            (offer_id, offer_id),
        ).fetchone()
        if recent >= MAX_PER_HOUR or open_here >= MAX_OPEN_PER_OFFER:
            raise TooManyReports
        try:
            conn.execute(
                "INSERT INTO reports (offer_id, channel_id, post_url, reason, note) "
                "VALUES (%s, %s, %s, %s, %s)",
                (offer_id, channel_id, post_url, reason, clean_note(note)),
            )
        except psycopg.errors.ForeignKeyViolation:
            # Deleted since it was read.
            raise OfferNotFound from None


@dataclass(frozen=True)
class Report:
    id: int
    created_at: datetime
    reason: str
    post_url: str
    offer_id: int | None
    note: str | None


def open_reports(conn: psycopg.Connection) -> list[Report]:
    rows = conn.execute(
        "SELECT id, created_at, reason, post_url, offer_id, note FROM reports "
        "WHERE status = 'open' ORDER BY created_at, id"
    ).fetchall()
    return [Report(*row) for row in rows]


def close_reports(conn: psycopg.Connection, ids: list[int], status: str) -> int:
    """Return how many open reports got this status."""
    return conn.execute(
        "UPDATE reports SET status = %s, handled_at = now() "
        "WHERE id = ANY (%s) AND status = 'open'",
        (status, ids),
    ).rowcount


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="python -m lguitou_api.reports")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--handled", type=int, nargs="+", metavar="ID")
    action.add_argument("--dismissed", type=int, nargs="+", metavar="ID")
    args = parser.parse_args(argv)

    with psycopg.connect(database_url(), autocommit=True, connect_timeout=10) as conn:
        if args.handled or args.dismissed:
            status = "handled" if args.handled else "dismissed"
            done = close_reports(conn, args.handled or args.dismissed, status)
            print(f"reports: {done} {status}")
            return 0
        found = open_reports(conn)
    for report in found:
        print(
            f"#{report.id} {report.created_at:%Y-%m-%d %H:%M} {report.reason} "
            f"offer={report.offer_id or '-'} {report.post_url}"
        )
        if report.note:
            # Written by a stranger: no terminal control characters get through.
            print("    " + " ".join(report.note.split()))
    print(f"reports: {len(found)} open")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
