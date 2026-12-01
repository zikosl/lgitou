"""Searches counted per week and per 30 days (decisions 0003 and 0009, P4).

The week starts on Sunday 00:00, Algiers time. The 30 days are counted from the
signup, or from the activation of the plan, again and again. Nothing is carried
over. Counters start again when the plan in force changes.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

import psycopg

from lguitou_api.accounts import plans

KINDS = ("photo", "name")
PERIOD = timedelta(days=30)
# Algiers is one hour ahead of UTC all year: Algeria has no summer time.
ALGIERS = timezone(timedelta(hours=1))


@dataclass(frozen=True)
class Usage:
    week_used: int
    week_limit: int
    month_used: int
    month_limit: int
    week_resets_at: datetime
    # The end of the 30 days, or of the plan when it comes first.
    month_resets_at: datetime

    @property
    def week_left(self) -> int:
        return max(0, self.week_limit - self.week_used)

    @property
    def month_left(self) -> int:
        return max(0, self.month_limit - self.month_used)

    @property
    def exhausted(self) -> str | None:
        """Which limit stops the next search: "month" first, as it lasts longer."""
        if self.month_left == 0:
            return "month"
        return "week" if self.week_left == 0 else None


def week_start(now: datetime) -> date:
    """The Sunday that opened the week of ``now`` in Algiers."""
    today = now.astimezone(ALGIERS).date()
    return today - timedelta(days=today.isoweekday() % 7)


def period_start(anchor: datetime, now: datetime) -> datetime:
    """The start of the 30 days in which ``now`` falls, counted from ``anchor``."""
    return anchor + max(0, (now - anchor) // PERIOD) * PERIOD


def limits_of(plan: plans.Plan, kind: str) -> tuple[int, int]:
    """(per week, per 30 days) of this kind of search."""
    if kind == "photo":
        return plan.limits.photo_week, plan.limits.photo_month
    if kind == "name":
        return plan.limits.name_week, plan.limits.name_month
    raise ValueError(kind)


def database_now(conn: psycopg.Connection) -> datetime:
    return conn.execute("SELECT now()").fetchone()[0]


def usage(
    conn: psycopg.Connection,
    user_id: int,
    plan: plans.Plan,
    kind: str,
    now: datetime,
) -> Usage:
    """What is used and left at ``now``. Reads only."""
    week_limit, month_limit = limits_of(plan, kind)
    week, period = week_start(now), period_start(plan.anchor, now)
    row = conn.execute(
        "SELECT week_start, week_count, period_start, period_count, subscription_id "
        "FROM usage_counters WHERE user_id = %s AND kind = %s",
        (user_id, kind),
    ).fetchone()
    week_used = month_used = 0
    if row and row[4] == plan.subscription_id:
        week_used = row[1] if row[0] >= week else 0
        month_used = row[3] if row[2] >= period else 0
    ends = period + PERIOD
    if plan.ends_at is not None:
        ends = min(ends, plan.ends_at)
    sunday = datetime.combine(week + timedelta(days=7), time(), ALGIERS)
    return Usage(week_used, week_limit, month_used, month_limit, sunday, ends)


# One statement: the row is locked, then the limits are checked on its latest
# state, so searches sent together cannot pass a limit. A request that started
# before a reset never moves the counters back.
_COUNT = """
    INSERT INTO usage_counters AS c (user_id, kind, week_start, week_count,
        period_start, period_count, subscription_id)
    VALUES (%(user)s, %(kind)s, %(week)s, 1, %(period)s, 1, %(plan)s)
    ON CONFLICT (user_id, kind) DO UPDATE SET
        week_start = CASE WHEN c.subscription_id = %(plan)s
            THEN greatest(c.week_start, %(week)s) ELSE %(week)s END,
        week_count = CASE WHEN c.subscription_id = %(plan)s
            AND c.week_start >= %(week)s THEN c.week_count ELSE 0 END + 1,
        period_start = CASE WHEN c.subscription_id = %(plan)s
            THEN greatest(c.period_start, %(period)s) ELSE %(period)s END,
        period_count = CASE WHEN c.subscription_id = %(plan)s
            AND c.period_start >= %(period)s THEN c.period_count ELSE 0 END + 1,
        subscription_id = %(plan)s,
        updated_at = now()
    WHERE CASE WHEN c.subscription_id = %(plan)s AND c.week_start >= %(week)s
            THEN c.week_count ELSE 0 END < %(week_limit)s
        AND CASE WHEN c.subscription_id = %(plan)s AND c.period_start >= %(period)s
            THEN c.period_count ELSE 0 END < %(month_limit)s
    RETURNING 1
"""


def count(
    conn: psycopg.Connection,
    user_id: int,
    plan: plans.Plan,
    kind: str,
    now: datetime,
) -> bool:
    """Count one search. False, and nothing written, when a limit is reached."""
    week_limit, month_limit = limits_of(plan, kind)
    if week_limit < 1 or month_limit < 1:
        return False
    row = conn.execute(
        _COUNT,
        {
            "user": user_id,
            "kind": kind,
            "week": week_start(now),
            "period": period_start(plan.anchor, now),
            "plan": plan.subscription_id,
            "week_limit": week_limit,
            "month_limit": month_limit,
        },
    ).fetchone()
    return row is not None
