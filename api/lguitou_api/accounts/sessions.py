"""Users and their sessions.

A session is a random token in a cookie. The database keeps its hash only.
"""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

import psycopg

LIFETIME = timedelta(days=30)
# 32 random bytes.
TOKEN_BYTES = 32


@dataclass(frozen=True)
class Account:
    """Who is asking: one user in one session."""

    user_id: int
    email: str | None
    created_at: datetime
    session_id: int
    device_id: int | None


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def user_for_email(conn: psycopg.Connection, email: str) -> tuple[int, bool]:
    """The account of this address, created if needed. (user id, newly created)"""
    row = conn.execute(
        "INSERT INTO users (email) VALUES (%s) ON CONFLICT (email) DO NOTHING "
        "RETURNING id",
        (email,),
    ).fetchone()
    if row:
        return row[0], True
    row = conn.execute("SELECT id FROM users WHERE email = %s", (email,)).fetchone()
    return row[0], False


def start(
    conn: psycopg.Connection, user_id: int, device_id: int | None = None
) -> str:
    """Open a session. Return the token, which exists nowhere else."""
    token = secrets.token_urlsafe(TOKEN_BYTES)
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, device_id, expires_at) "
        "VALUES (%s, %s, %s, now() + %s)",
        (token_hash(token), user_id, device_id, LIFETIME),
    )
    return token


def find(conn: psycopg.Connection, token: str) -> Account | None:
    row = conn.execute(
        "SELECT u.id, u.email, u.created_at, s.id, s.device_id "
        "FROM sessions s JOIN users u ON u.id = s.user_id "
        "LEFT JOIN devices d ON d.id = s.device_id "
        "WHERE s.token_hash = %s AND s.revoked_at IS NULL AND s.expires_at > now() "
        "AND d.revoked_at IS NULL",
        (token_hash(token),),
    ).fetchone()
    return Account(*row) if row else None


def keep_newest(conn: psycopg.Connection, user_id: int, most: int) -> None:
    """Close the oldest live sessions beyond ``most``."""
    conn.execute(
        "UPDATE sessions SET revoked_at = now() WHERE id IN ("
        "SELECT id FROM sessions WHERE user_id = %s AND revoked_at IS NULL "
        "AND expires_at > now() ORDER BY created_at DESC, id DESC OFFSET %s)",
        (user_id, most),
    )


def end(conn: psycopg.Connection, token: str) -> None:
    conn.execute(
        "UPDATE sessions SET revoked_at = now() "
        "WHERE token_hash = %s AND revoked_at IS NULL",
        (token_hash(token),),
    )


def delete_account(conn: psycopg.Connection, user_id: int) -> None:
    """Erase the user and everything tied to the person.

    Sessions, devices, searches, counters and saved offers go with the user row.
    Login codes know the address only: they are deleted by it.
    """
    with conn.transaction():
        conn.execute(
            "DELETE FROM otp_codes WHERE email = "
            "(SELECT email FROM users WHERE id = %s)",
            (user_id,),
        )
        conn.execute("DELETE FROM users WHERE id = %s", (user_id,))
