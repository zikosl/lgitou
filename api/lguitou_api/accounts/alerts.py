"""Arrival alerts by Telegram bot (task 22).

scan(): new offers matching an alert go to the outbox, once per alert and offer.
deliver(): one message per user for what waits, at most DAILY_MESSAGES a day.
A blocked bot (403) erases the link; a rate limit (429) leaves the rows for later.
"""

import hashlib
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

import psycopg

from lguitou_api.search import results
from lguitou_api.search.text import (
    EmptyQuery,
    Filters,
    concepts,
    load_synonyms,
    match_offers,
)

DAILY_MESSAGES = 10
TOKEN_MINUTES = 15
# Same product or very close: a similar offer is not worth a message.
WORTH_A_MESSAGE = results.Tier.VERY_CLOSE
# Offers older than this are not announced as new.
SCAN_DAYS = 2
STOP_TEXT = "/stop"


class AlertLimit(Exception):
    def __init__(self, most: int):
        super().__init__("alert limit")
        self.most = most


class ConsentMissing(Exception):
    pass


class Blocked(Exception):
    """Telegram refused: the user blocked the bot (403)."""


class RateLimited(Exception):
    """Telegram asked to slow down (429)."""


@dataclass(frozen=True)
class Alert:
    id: int
    query: str
    active: bool
    created_at: datetime


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create(conn: psycopg.Connection, user_id: int, query: str, *, most: int) -> int:
    query = " ".join(query.split())
    if len(query) < 2 or len(query) > 80:
        raise EmptyQuery(query)
    with conn.transaction():
        conn.execute("SELECT 1 FROM users WHERE id = %s FOR UPDATE", (user_id,))
        count = conn.execute(
            "SELECT count(*) FROM alerts WHERE user_id = %s", (user_id,)
        ).fetchone()[0]
        if count >= most:
            raise AlertLimit(most)
        return conn.execute(
            "INSERT INTO alerts (user_id, query) VALUES (%s, %s) RETURNING id",
            (user_id, query),
        ).fetchone()[0]


def listed(conn: psycopg.Connection, user_id: int) -> list[Alert]:
    rows = conn.execute(
        "SELECT id, query, active, created_at FROM alerts WHERE user_id = %s "
        "ORDER BY id DESC",
        (user_id,),
    ).fetchall()
    return [Alert(*row) for row in rows]


def remove(conn: psycopg.Connection, user_id: int, alert_id: int) -> bool:
    return (
        conn.execute(
            "DELETE FROM alerts WHERE id = %s AND user_id = %s", (alert_id, user_id)
        ).rowcount
        == 1
    )


def link_state(conn: psycopg.Connection, user_id: int) -> str:
    """'none', 'pending' or 'active'."""
    row = conn.execute(
        "SELECT status FROM telegram_links WHERE user_id = %s", (user_id,)
    ).fetchone()
    return row[0] if row else "none"


def start_link(
    conn: psycopg.Connection, user_id: int, *, consent: bool, version: str
) -> str:
    """Record the consent, return the raw token for t.me/<bot>?start=<token>."""
    if not consent:
        raise ConsentMissing
    token = secrets.token_urlsafe(24)
    with conn.transaction():
        conn.execute(
            "INSERT INTO telegram_links (user_id, consent_at, consent_version) "
            "VALUES (%s, now(), %s) ON CONFLICT (user_id) DO UPDATE "
            "SET consent_at = now(), consent_version = EXCLUDED.consent_version",
            (user_id, version),
        )
        conn.execute("DELETE FROM telegram_link_tokens WHERE user_id = %s", (user_id,))
        conn.execute(
            "INSERT INTO telegram_link_tokens (token_hash, user_id, expires_at) "
            "VALUES (%s, %s, now() + make_interval(mins => %s))",
            (_hash(token), user_id, TOKEN_MINUTES),
        )
    return token


def confirm_start(
    conn: psycopg.Connection, token: str, *, chat_id: int, private: bool
) -> bool:
    """The bot got /start <token>. Only a private chat can be linked."""
    if not private or not token or len(token) > 64:
        return False
    with conn.transaction():
        row = conn.execute(
            "UPDATE telegram_link_tokens SET used_at = now() "
            "WHERE token_hash = %s AND used_at IS NULL AND expires_at > now() "
            "RETURNING user_id",
            (_hash(token),),
        ).fetchone()
        if row is None:
            return False
        # One chat for one user: the older link of this chat is erased.
        conn.execute(
            "DELETE FROM telegram_links WHERE chat_id = %s AND user_id <> %s",
            (chat_id, row[0]),
        )
        return (
            conn.execute(
                "UPDATE telegram_links SET chat_id = %s, status = 'active', "
                "linked_at = now() WHERE user_id = %s",
                (chat_id, row[0]),
            ).rowcount
            == 1
        )


def unlink(
    conn: psycopg.Connection, *, user_id: int | None = None, chat_id: int | None = None
) -> bool:
    """/stop, the button in the app, or a blocked bot: chat_id is erased."""
    if user_id is not None:
        done = conn.execute("DELETE FROM telegram_links WHERE user_id = %s", (user_id,))
    else:
        done = conn.execute("DELETE FROM telegram_links WHERE chat_id = %s", (chat_id,))
    return done.rowcount == 1


def scan(conn: psycopg.Connection) -> int:
    """Put the new matching offers of every alert in the outbox. Return the count."""
    synonyms = load_synonyms(conn)
    alerts = conn.execute(
        "SELECT a.id, a.query, a.created_at FROM alerts a "
        "JOIN telegram_links l ON l.user_id = a.user_id AND l.status = 'active' "
        "WHERE a.active ORDER BY a.id"
    ).fetchall()
    added = 0
    for alert_id, query, created_at in alerts:
        try:
            wanted = concepts(query, synonyms)
        except EmptyQuery:
            continue
        if not wanted:
            continue
        matches = match_offers(conn, wanted, Filters(days=SCAN_DAYS))
        ids = [o for o, (tier, _) in matches.items() if tier <= WORTH_A_MESSAGE]
        if not ids:
            continue
        # Only what arrived after the alert was made.
        added += conn.execute(
            "INSERT INTO alert_events (alert_id, offer_id) "
            "SELECT %s, o.id FROM offers o WHERE o.id = ANY (%s) "
            "AND o.created_at > %s ON CONFLICT DO NOTHING",
            (alert_id, ids, created_at),
        ).rowcount
    return added


def message(lines: list[str], base_url: str) -> str:
    """User-facing text, Darija. No wholesaler contact: it stays in the app."""
    body = "\n".join(lines)
    return f"لقيتو: وصلك عرض جديد\n{body}\n{base_url}\nباش توقف التنبيهات: {STOP_TEXT}"


def _line(title, price, wilaya) -> str:
    parts = [
        title or "",
        f"{price:g} دج" if price is not None else "",
        f"ولاية {wilaya}" if wilaya else "",
    ]
    return " · ".join(p for p in parts if p)


def deliver(
    conn: psycopg.Connection, send: Callable[[int, str], None], *, base_url: str
) -> int:
    """Send what waits. Return the number of messages."""
    users = conn.execute(
        "SELECT DISTINCT l.user_id, l.chat_id FROM alert_events e "
        "JOIN alerts a ON a.id = e.alert_id "
        "JOIN telegram_links l ON l.user_id = a.user_id AND l.status = 'active' "
        "WHERE e.sent_at IS NULL ORDER BY l.user_id"
    ).fetchall()
    sent = 0
    for user_id, chat_id in users:
        today = conn.execute(
            "SELECT count(DISTINCT e.sent_at) FROM alert_events e "
            "JOIN alerts a ON a.id = e.alert_id WHERE a.user_id = %s "
            "AND e.sent_at > now() - interval '1 day'",
            (user_id,),
        ).fetchone()[0]
        if today >= DAILY_MESSAGES:
            continue
        rows = conn.execute(
            "SELECT e.id, o.title, o.price_dzd, o.wilaya_code FROM alert_events e "
            "JOIN alerts a ON a.id = e.alert_id JOIN offers o ON o.id = e.offer_id "
            "WHERE a.user_id = %s AND e.sent_at IS NULL ORDER BY e.id LIMIT 5",
            (user_id,),
        ).fetchall()
        lines = [_line(t, p, w) for _, t, p, w in rows]
        try:
            send(chat_id, message(lines, base_url))
        except Blocked:
            unlink(conn, chat_id=chat_id)
            continue
        except RateLimited:
            break
        # One now() for the batch: the daily count is of messages, not rows.
        conn.execute(
            "UPDATE alert_events SET sent_at = now() WHERE id = ANY (%s)",
            ([r[0] for r in rows],),
        )
        sent += 1
    return sent
