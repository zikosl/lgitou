"""KPI of the product, read from the database (task 18).

    python -m lguitou_api.dashboard [--days 7]

Days are Algiers days. Only totals are printed: a query shows up only when it
was searched at least MIN_QUERY times, and never with who typed it. A
"match" is a search whose best tier is 1 or 2 (same product, very close); a
"zero result" has tier 5 (nothing, not even the same category).
"""

import argparse
import sys

import psycopg

from lguitou_api.config import database_url

MIN_QUERY = 2
TOP = 5
DAY = "(created_at AT TIME ZONE 'Africa/Algiers')::date"
TODAY = "(now() AT TIME ZONE 'Africa/Algiers')::date"
FUNNEL = ("quota_wall_seen", "upgrade_panel_open", "upgrade_whatsapp_click")


def searches_per_day(conn, days):
    return conn.execute(
        f"SELECT {DAY} AS day, count(*) FILTER (WHERE kind = 'photo'), "
        "count(*) FILTER (WHERE kind = 'name'), "
        "count(*) FILTER (WHERE best_tier <= 2), "
        "count(*) FILTER (WHERE best_tier = 5), count(*) FROM searches "
        f"WHERE {DAY} > {TODAY} - %s GROUP BY 1 ORDER BY 1",
        (days,),
    ).fetchall()


def top_queries(conn, days, *, not_found: bool):
    return conn.execute(
        "SELECT lower(query_text), count(*) FROM searches "
        f"WHERE kind = 'name' AND {DAY} > {TODAY} - %s "
        "AND (best_tier = 5) = %s GROUP BY 1 HAVING count(*) >= %s "
        "ORDER BY 2 DESC, 1 LIMIT %s",
        (days, not_found, MIN_QUERY, TOP),
    ).fetchall()


def signups_per_day(conn, days):
    return conn.execute(
        f"SELECT {DAY}, count(*) FROM users WHERE {DAY} > {TODAY} - %s "
        "GROUP BY 1 ORDER BY 1",
        (days,),
    ).fetchall()


def retention(conn, days, after: int) -> tuple[int, int]:
    """(came back on day ``after``, signed up), among users old enough.

    Cohort: signups of the last ``days`` + 7 days at least ``after`` days ago.
    A user comes back with a search on the Algiers day signup + ``after``.
    """
    return conn.execute(
        "SELECT count(*) FILTER (WHERE EXISTS (SELECT 1 FROM searches s "
        "WHERE s.user_id = u.id AND "
        "(s.created_at AT TIME ZONE 'Africa/Algiers')::date = u.day + %(n)s)), "
        "count(*) FROM (SELECT id, (created_at AT TIME ZONE 'Africa/Algiers')::date "
        f"AS day FROM users) u WHERE u.day <= {TODAY} - %(n)s "
        f"AND u.day > {TODAY} - %(days)s - 7",
        {"n": after, "days": days},
    ).fetchone()


def event_counts(conn, days) -> dict[str, tuple[int, int]]:
    """name -> (events, distinct users) in the window."""
    rows = conn.execute(
        "SELECT name, count(*), count(DISTINCT user_id) FROM events "
        f"WHERE {DAY} > {TODAY} - %s GROUP BY 1",
        (days,),
    ).fetchall()
    return {name: (n, users) for name, n, users in rows}


def paid_activations(conn, days) -> int:
    return conn.execute(
        "SELECT count(*) FROM subscriptions WHERE source = 'paid' "
        "AND (activated_at AT TIME ZONE 'Africa/Algiers')::date > "
        f"{TODAY} - %s",
        (days,),
    ).fetchone()[0]


def plan_distribution(conn) -> list[tuple[str, int]]:
    """Users by the plan they have now (free includes the trial week)."""
    return conn.execute(
        "SELECT coalesce(p.plan_code, 'free'), count(*) FROM users u "
        "LEFT JOIN LATERAL (SELECT s.plan_code FROM subscription_members m "
        "JOIN subscriptions s ON s.id = m.subscription_id "
        "WHERE m.user_id = u.id AND s.cancelled_at IS NULL "
        "AND s.starts_at <= now() AND s.ends_at > now() "
        "ORDER BY s.ends_at DESC LIMIT 1) p ON true GROUP BY 1 ORDER BY 2 DESC, 1"
    ).fetchall()


def pct(part: int, whole: int) -> str:
    return f"{100 * part / whole:.0f}%" if whole else "-"


def report(conn: psycopg.Connection, days: int) -> str:
    lines = [f"dashboard: last {days} d (Algiers days)"]
    rows = searches_per_day(conn, days)
    lines.append("searches/day  day photo name total")
    for day, photo, name, _, _, total in rows:
        lines.append(f"  {day} {photo} {name} {total}")
    total = sum(r[5] for r in rows)
    lines.append(
        f"match rate (tier 1-2): {pct(sum(r[3] for r in rows), total)} "
        f"| zero-result rate (tier 5): {pct(sum(r[4] for r in rows), total)} "
        f"| n={total}"
    )
    for title, missing in (("top queries", False), ("top not-found", True)):
        found = top_queries(conn, days, not_found=missing)
        lines.append(f"{title} (>= {MIN_QUERY}x):")
        lines += [f"  {n}x {text}" for text, n in found] or ["  none"]
    lines.append("signups/day: " + (", ".join(
        f"{day} {n}" for day, n in signups_per_day(conn, days)) or "none"))
    for after in (1, 7):
        back, cohort = retention(conn, days, after)
        lines.append(f"retention D{after}: {back}/{cohort} ({pct(back, cohort)})")
    counts = event_counts(conn, days)
    lines.append("events (count / users):")
    for name in FUNNEL:
        n, users = counts.get(name, (0, 0))
        lines.append(f"  {name} {n} / {users}")
    wall, click = counts.get(FUNNEL[0], (0, 0))[1], counts.get(FUNNEL[2], (0, 0))[1]
    lines.append(
        f"funnel: wall users {wall} -> whatsapp click users {click} "
        f"({pct(click, wall)}) -> paid activations {paid_activations(conn, days)}"
    )
    lines.append("plans: " + ", ".join(
        f"{code} {n}" for code, n in plan_distribution(conn)))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m lguitou_api.dashboard")
    parser.add_argument("--days", type=int, default=7)
    args = parser.parse_args(argv)
    if not 1 <= args.days <= 365:
        print("dashboard: --days must be 1..365", file=sys.stderr)
        return 1
    try:
        with psycopg.connect(
            database_url(), autocommit=True, connect_timeout=10
        ) as conn:
            print(report(conn, args.days))
    except (psycopg.Error, RuntimeError) as error:
        print(f"dashboard: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
