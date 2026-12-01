"""Login codes sent by e-mail (docs/decisions/0009, P1).

Six digits, ten minutes, five tries, counted in PostgreSQL in single statements so
that requests sent together cannot get more tries or more codes.
"""

import hashlib
import hmac
import re
import secrets
from datetime import timedelta

import psycopg

DIGITS = 6
LIFETIME = timedelta(minutes=10)
MAX_ATTEMPTS = 5
PER_EMAIL_HOUR = 3
# All addresses together. A starting value, to be revised with real use.
PER_HOUR = 30
# Per network address, counted in Redis by the caller.
PER_IP_HOUR = 10
MAX_EMAIL = 254

_EMAIL = re.compile(
    r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@"
    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}"
)
# One code at a time is counted and written, so the limits hold.
_LOCK_KEY = 6_118_240_553_901_772_134


class TooManyCodes(Exception):
    """A limit of the hour is reached: no code was made."""


def normalize_email(raw: str) -> str | None:
    """The address as accounts keep it, None when it is not one."""
    email = raw.strip().lower()
    if len(email) > MAX_EMAIL or not _EMAIL.fullmatch(email):
        return None
    return email


def _mac(key: bytes, email: str, code: str) -> str:
    return hmac.new(key, f"otp\n{email}\n{code}".encode(), hashlib.sha256).hexdigest()


def create_code(conn: psycopg.Connection, key: bytes, email: str) -> str:
    """A new code, which closes the older ones. ``conn`` autocommits."""
    code = f"{secrets.randbelow(10**DIGITS):0{DIGITS}d}"
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK_KEY,))
        mine, everyone = conn.execute(
            "SELECT count(*) FILTER (WHERE email = %s), count(*) FROM otp_codes "
            "WHERE created_at > now() - interval '1 hour'",
            (email,),
        ).fetchone()
        if mine >= PER_EMAIL_HOUR or everyone >= PER_HOUR:
            raise TooManyCodes
        conn.execute(
            "UPDATE otp_codes SET closed_at = now() "
            "WHERE email = %s AND closed_at IS NULL",
            (email,),
        )
        conn.execute(
            "INSERT INTO otp_codes (email, code_mac, expires_at) "
            "VALUES (%s, %s, now() + %s)",
            (email, _mac(key, email, code), LIFETIME),
        )
    return code


def verify_code(conn: psycopg.Connection, key: bytes, email: str, code: str) -> bool:
    """True once for the right code. Every call that finds an open code uses a try."""
    # The row is locked by the update and its conditions are checked again after
    # the wait: tries made together are still counted one by one.
    found = conn.execute(
        """
        UPDATE otp_codes SET attempts = attempts + 1
        WHERE id = (
                SELECT id FROM otp_codes WHERE email = %(email)s
                ORDER BY created_at DESC, id DESC LIMIT 1
            )
            AND closed_at IS NULL AND expires_at > now() AND attempts < %(max)s
        RETURNING id, code_mac
        """,
        {"email": email, "max": MAX_ATTEMPTS},
    ).fetchone()
    if found is None or not hmac.compare_digest(found[1], _mac(key, email, code)):
        return False
    # Only one of two right answers sent together gets in.
    return (
        conn.execute(
            "UPDATE otp_codes SET closed_at = now() "
            "WHERE id = %s AND closed_at IS NULL",
            (found[0],),
        ).rowcount
        == 1
    )
