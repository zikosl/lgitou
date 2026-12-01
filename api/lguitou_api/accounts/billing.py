"""What a seller who reached a limit is offered (docs/decisions/0009, P6).

Nothing is paid here: a message is prepared for WhatsApp. Prices come from the
versioned price rows. The payment page is a later task.
"""

import os
import re
from dataclasses import dataclass

import psycopg

from lguitou_api.accounts import plans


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


def upgrade(
    conn: psycopg.Connection, user_id: int
) -> tuple[plans.Plan, Offer | None, int]:
    plan = plans.current_plan(conn, user_id)
    return plan, next_plan(conn, plan.code), preselected_days(conn, user_id)
