"""The plan a user has now, and what it allows (decisions 0001, 0003, 0009).

A paid subscription uses the limits it was sold with. A free account uses the
newest free version already in force.
"""

from dataclasses import dataclass, fields
from datetime import datetime, timedelta, timezone

import psycopg


@dataclass(frozen=True)
class Limits:
    """One row of plan_entitlements: what is counted or allowed. None: no limit."""

    photo_week: int
    photo_month: int
    name_week: int
    name_month: int
    offers_per_search: int | None
    comparison: bool
    similar_products: bool
    arrived_today_limit: int | None
    arrived_today_filters: bool
    saved_max: int
    alerts_max: int
    devices_max: int
    active_sessions_max: int
    device_swaps_week: int
    trial_days: int


_COLUMNS = ", ".join(f"e.{field.name}" for field in fields(Limits))


@dataclass(frozen=True)
class Plan:
    code: str
    limits: Limits
    # 0 for the free plan. Counters start again when it changes.
    subscription_id: int
    # The 30 day periods are counted from here: signup, or activation.
    anchor: datetime
    # None for the free plan.
    ends_at: datetime | None
    # Set during the trial week of a free account.
    trial_until: datetime | None


@dataclass(frozen=True)
class Access:
    """What one answer may show."""

    # None: every offer.
    offers_per_search: int | None
    comparison: bool
    similar_products: bool
    today_limit: int | None
    today_filters: bool


# Accounts off (this machine only): nothing is held back.
EVERYTHING = Access(None, True, True, None, True)


def access(plan: Plan) -> Access:
    limits = plan.limits
    if plan.trial_until is not None:
        # The first week shows what the first paid plan shows: every offer, the
        # comparison and the whole feed. Similar products stay out, and the
        # counters are those of the free plan.
        return Access(None, True, limits.similar_products, None, False)
    return Access(
        limits.offers_per_search,
        limits.comparison,
        limits.similar_products,
        limits.arrived_today_limit,
        limits.arrived_today_filters,
    )


_PAID = f"""
    SELECT s.plan_code, s.id, s.starts_at, s.ends_at, {_COLUMNS}
    FROM subscription_members m
    JOIN subscriptions s ON s.id = m.subscription_id
    JOIN plan_entitlements e ON e.id = s.entitlements_id
    JOIN plans p ON p.code = s.plan_code
    WHERE m.user_id = %(user)s AND s.cancelled_at IS NULL
        AND s.starts_at <= %(now)s AND s.ends_at > %(now)s
    ORDER BY p.sort_order DESC, s.ends_at DESC, s.id DESC
    LIMIT 1
"""

_FREE = f"""
    SELECT u.created_at, u.trial_eligible, {_COLUMNS}
    FROM users u
    CROSS JOIN LATERAL (
        SELECT * FROM plan_entitlements
        WHERE plan_code = 'free' AND effective_from <= %(now)s
        ORDER BY version DESC
        LIMIT 1
    ) AS e
    WHERE u.id = %(user)s
"""


def visitor_access(conn: psycopg.Connection) -> Access:
    """What someone without an account sees: the free plan, without its trial."""
    row = conn.execute(
        f"SELECT {_COLUMNS} FROM plan_entitlements e "
        "WHERE plan_code = 'free' AND effective_from <= now() "
        "ORDER BY version DESC LIMIT 1"
    ).fetchone()
    if row is None:
        raise LookupError("no free plan in force")
    now = datetime.now(timezone.utc)
    return access(Plan("free", Limits(*row), 0, now, None, None))


def current_plan(
    conn: psycopg.Connection, user_id: int, now: datetime | None = None
) -> Plan:
    """The plan of this user at ``now`` (for tests; the database clock otherwise)."""
    if now is None:
        now = conn.execute("SELECT now()").fetchone()[0]
    values = {"user": user_id, "now": now}
    paid = conn.execute(_PAID, values).fetchone()
    if paid:
        code, subscription, starts, ends, *limits = paid
        return Plan(code, Limits(*limits), subscription, starts, ends, None)
    free = conn.execute(_FREE, values).fetchone()
    if free is None:
        raise LookupError(f"no free plan in force for user {user_id}")
    created, eligible, *columns = free
    limits = Limits(*columns)
    until = created + timedelta(hours=24 * limits.trial_days)
    trial = until.astimezone(timezone.utc) if eligible and now < until else None
    return Plan("free", limits, 0, created, None, trial)
