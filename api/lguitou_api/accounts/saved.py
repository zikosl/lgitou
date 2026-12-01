"""Offers a user keeps (docs/decisions/0009, P6)."""

import re
from dataclasses import dataclass
from datetime import datetime

import psycopg

MAX_TITLE = 200
# A number long enough to be a phone number, with or without separators. A title
# is written by a stranger and outlives the offer here.
_PHONE = re.compile(r"\+?\d(?:[\s.\-/()]{0,2}\d){7,}")


class SavedLimit(Exception):
    def __init__(self, most: int):
        super().__init__("saved limit")
        self.most = most


def without_numbers(title: str | None) -> str | None:
    if title is None:
        return None
    return " ".join(_PHONE.sub(" ", title).split())[:MAX_TITLE] or None


@dataclass(frozen=True)
class Saved:
    id: int
    # None: the offer is no longer there.
    offer_id: int | None
    title: str | None
    post_url: str
    saved_at: datetime


def save(
    conn: psycopg.Connection,
    user_id: int,
    *,
    offer_id: int,
    channel_id: int,
    title: str | None,
    post_url: str,
    most: int,
) -> int:
    """Keep a shown offer. Return its saved id; saving twice keeps one."""
    with conn.transaction():
        # One at a time for a user: the limit holds.
        conn.execute("SELECT 1 FROM users WHERE id = %s FOR UPDATE", (user_id,))
        found = conn.execute(
            "SELECT id FROM saved_offers WHERE user_id = %s AND offer_id = %s",
            (user_id, offer_id),
        ).fetchone()
        if found:
            return found[0]
        # Saved offers stay after a smaller plan: only adding is stopped.
        count = conn.execute(
            "SELECT count(*) FROM saved_offers WHERE user_id = %s", (user_id,)
        ).fetchone()[0]
        if count >= most:
            raise SavedLimit(most)
        return conn.execute(
            "INSERT INTO saved_offers (user_id, offer_id, channel_id, "
            "tg_message_id, title, post_url) "
            "SELECT %s, o.id, o.channel_id, p.tg_message_id, %s, %s "
            "FROM offers o JOIN raw_posts p ON p.id = o.raw_post_id "
            "WHERE o.id = %s AND o.channel_id = %s RETURNING id",
            (user_id, without_numbers(title), post_url, offer_id, channel_id),
        ).fetchone()[0]


# The post was read again: its offer is found when there is only one.
_REBIND = """
    UPDATE saved_offers s SET offer_id = found.offer_id
    FROM (
        SELECT s2.id, min(o.id) AS offer_id
        FROM saved_offers s2
        JOIN raw_posts p ON p.channel_id = s2.channel_id
            AND p.tg_message_id = s2.tg_message_id
        JOIN offers o ON o.raw_post_id = p.id AND o.status = 'active'
        WHERE s2.user_id = %(user)s AND s2.offer_id IS NULL
        GROUP BY s2.id
        HAVING count(*) = 1
    ) AS found
    WHERE s.id = found.id AND NOT EXISTS (
        SELECT 1 FROM saved_offers k
        WHERE k.user_id = %(user)s AND k.offer_id = found.offer_id
    )
"""


def listed(conn: psycopg.Connection, user_id: int) -> list[Saved]:
    """Newest first."""
    try:
        conn.execute(_REBIND, {"user": user_id})
    except psycopg.errors.UniqueViolation:
        # Two saved posts found the same offer together: next time.
        pass
    rows = conn.execute(
        "SELECT id, offer_id, title, post_url, saved_at FROM saved_offers "
        "WHERE user_id = %s ORDER BY saved_at DESC, id DESC",
        (user_id,),
    ).fetchall()
    return [Saved(*row) for row in rows]


def remove(conn: psycopg.Connection, user_id: int, saved_id: int) -> bool:
    return (
        conn.execute(
            "DELETE FROM saved_offers WHERE id = %s AND user_id = %s",
            (saved_id, user_id),
        ).rowcount
        == 1
    )
