"""What a seller who reached a limit is offered (docs/decisions/0009, P6).

Nothing is paid here: a message is prepared for WhatsApp. Prices come from the
versioned price rows. The payment page is a later task.
"""

import os
import re
from dataclasses import dataclass, fields, replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg

from lguitou_api.accounts import plans


# Decision 0001: price lock for the first 300 payers, or until 2027-03-31.
FOUNDING_LIMIT = 300
FOUNDING_UNTIL = datetime(2027, 4, 1, tzinfo=ZoneInfo("Africa/Algiers"))


@dataclass(frozen=True)
class Founding:
    open: bool
    taken: int
    limit: int
    until: str  # last day, ISO date


def founding_status(conn: psycopg.Connection, now: datetime | None = None) -> Founding:
    """Real count of people who paid (grants do not count). Never invented."""
    taken = conn.execute(
        "SELECT count(DISTINCT owner_user_id) FROM subscriptions "
        "WHERE source = 'paid' AND owner_user_id IS NOT NULL"
    ).fetchone()[0]
    now = now or datetime.now(FOUNDING_UNTIL.tzinfo)
    return Founding(
        open=taken < FOUNDING_LIMIT and now < FOUNDING_UNTIL,
        taken=taken,
        limit=FOUNDING_LIMIT,
        until="2027-03-31",
    )


# A founder keeps the price if the next payment comes this soon after the end.
RENEWAL_GRACE = timedelta(days=7)


@dataclass(frozen=True)
class Quote:
    """What one seller pays for one plan and duration today."""

    price_id: int
    price_dzd: int
    # Still one of the founding payers once this is paid.
    founder: bool
    # Date of the price list the plan is locked to; None: no lock.
    locked_at: datetime | None


def _price_at(
    conn: psycopg.Connection, plan_code: str, days: int, at: datetime
) -> tuple[int, int] | None:
    return conn.execute(
        "SELECT id, price_dzd FROM plan_prices WHERE plan_code = %s "
        "AND duration_days = %s AND effective_from <= %s "
        "ORDER BY version DESC LIMIT 1",
        (plan_code, days, at),
    ).fetchone()


def quote(
    conn: psycopg.Connection, user_id: int | None, plan_code: str, days: int
) -> Quote | None:
    """The price for ``user_id`` (None: a visitor). None when not on sale.

    Founding price lock (decision 0001): it covers both durations of a plan
    bought while the offer was open, as long as every payment comes before the
    end of the period or within 7 days after it. A lower price is never refused.
    """
    now = conn.execute("SELECT now()").fetchone()[0]
    current = _price_at(conn, plan_code, days, now)
    if current is None:
        return None
    if user_id is None:
        return Quote(*current, founder=False, locked_at=None)
    open_now = founding_status(conn, now).open
    last = conn.execute(
        "SELECT founder, coalesce(cancelled_at, ends_at) FROM subscriptions "
        "WHERE owner_user_id = %s AND source = 'paid' ORDER BY 2 DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    founder = open_now if last is None else last[0] and now <= last[1] + RENEWAL_GRACE
    if not founder:
        return Quote(*current, founder=False, locked_at=None)
    locked_at = conn.execute(
        "SELECT min(price_locked_at) FROM subscriptions "
        "WHERE owner_user_id = %s AND plan_code = %s",
        (user_id, plan_code),
    ).fetchone()[0]
    if locked_at is None:
        return Quote(*current, founder=True, locked_at=now if open_now else None)
    locked = _price_at(conn, plan_code, days, locked_at)
    best = locked if locked is not None and locked[1] < current[1] else current
    return Quote(*best, founder=True, locked_at=locked_at)


@dataclass(frozen=True)
class Offer:
    """The next bigger plan and its prices."""

    code: str
    photo_week: int
    photo_month: int
    name_week: int
    name_month: int
    # Days -> price in DA, tax included.
    prices: dict[int, int]


def next_plan(conn: psycopg.Connection, current: str) -> Offer | None:
    """The plan just above ``current``, with the prices in force. None at the top."""
    row = conn.execute(
        """
        SELECT p.code, e.photo_week, e.photo_month, e.name_week, e.name_month
        FROM plans p
        JOIN LATERAL (
            SELECT * FROM plan_entitlements
            WHERE plan_code = p.code AND effective_from <= now()
            ORDER BY version DESC LIMIT 1
        ) AS e ON true
        WHERE p.sort_order > (SELECT sort_order FROM plans WHERE code = %s)
        ORDER BY p.sort_order LIMIT 1
        """,
        (current,),
    ).fetchone()
    if row is None:
        return None
    prices = dict(
        conn.execute(
            "SELECT DISTINCT ON (duration_days) duration_days, price_dzd "
            "FROM plan_prices WHERE plan_code = %s AND effective_from <= now() "
            "ORDER BY duration_days, version DESC",
            (row[0],),
        ).fetchall()
    )
    return Offer(*row, prices=prices) if prices else None


def preselected_days(conn: psycopg.Connection, user_id: int) -> int:
    """30 days for a first payment, 90 for a renewal (decision 0002)."""
    paid = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM subscription_members m "
        "JOIN subscriptions s ON s.id = m.subscription_id "
        "WHERE m.user_id = %s AND s.source = 'paid')",
        (user_id,),
    ).fetchone()[0]
    return 90 if paid else 30


def whatsapp_number() -> str | None:
    """WHATSAPP_NUMBER as wa.me wants it, None when absent or not a number."""
    raw = os.environ.get("WHATSAPP_NUMBER", "").strip()
    digits = re.sub(r"[\s.\-()+]", "", raw)
    return digits if re.fullmatch(r"[1-9]\d{7,14}", digits) else None


def personal_prices(
    conn: psycopg.Connection, user_id: int | None, plan_code: str
) -> tuple[dict[int, int], bool]:
    """(days -> price for this seller, whether any of them is under the lock)."""
    found = {days: quote(conn, user_id, plan_code, days) for days in (30, 90)}
    found = {days: q for days, q in found.items() if q is not None}
    locked = any(
        q.price_dzd < quote(conn, None, plan_code, days).price_dzd
        for days, q in found.items()
    )
    return {days: q.price_dzd for days, q in found.items()}, locked


def upgrade(
    conn: psycopg.Connection, user_id: int
) -> tuple[plans.Plan, Offer | None, int]:
    plan = plans.current_plan(conn, user_id)
    offer = next_plan(conn, plan.code)
    if offer is not None:
        offer = replace(offer, prices=personal_prices(conn, user_id, offer.code)[0])
    return plan, offer, preselected_days(conn, user_id)


@dataclass(frozen=True)
class Listed:
    """One line of the price page."""

    code: str
    accounts: int
    photo_week: int
    photo_month: int
    name_week: int
    name_month: int
    offers_per_search: int | None
    comparison: bool
    similar_products: bool
    price_history_days: int | None
    arrived_today_feed: str
    arrived_today_limit: int | None
    arrived_today_filters: bool
    alerts_max: int
    saved_max: int
    devices_max: int
    trial_days: int
    # Days -> price in DA for this visitor. Empty for the free plan.
    prices: dict[int, int]
    # These prices are below the public ones, thanks to the founding lock.
    locked: bool


def catalogue(conn: psycopg.Connection, user_id: int | None) -> list[Listed]:
    """Every plan with its limits and prices in force, smallest first."""
    columns = [f.name for f in fields(Listed)][1:-2]
    rows = conn.execute(
        f"SELECT p.code, {', '.join('e.' + c for c in columns)} FROM plans p "
        "JOIN LATERAL (SELECT * FROM plan_entitlements "
        "WHERE plan_code = p.code AND effective_from <= now() "
        "ORDER BY version DESC LIMIT 1) AS e ON true ORDER BY p.sort_order"
    ).fetchall()
    listed = []
    for row in rows:
        prices, locked = personal_prices(conn, user_id, row[0])
        listed.append(Listed(*row, prices=prices, locked=locked))
    return listed
