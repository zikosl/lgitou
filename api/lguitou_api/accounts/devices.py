"""Devices of an account and the trial week (docs/decisions/0009, P2).

A device is a random identifier kept in a cookie. Nothing about the phone itself
is read. A deleted cookie therefore looks like a new device: the weekly swap lets
that through once.
"""

import hashlib
import hmac
from datetime import datetime, timedelta

import psycopg

from lguitou_api.accounts import plans

MAX_ACCOUNTS_PER_DEVICE = 2
SWAP_WINDOW = timedelta(days=7)
GMAIL = ("gmail.com", "googlemail.com")


class DeviceRefused(Exception):
    """This login may not open a session on this device."""

    def __init__(self, code: str, available_at: datetime | None = None):
        super().__init__(code)
        self.code = code
        # From when a swap is possible again.
        self.available_at = available_at


def keyed(key: bytes, purpose: str, value: str) -> str:
    return hmac.new(key, f"{purpose}\n{value}".encode(), hashlib.sha256).hexdigest()


def same_mailbox(email: str) -> str:
    """One form for the addresses that reach one mailbox, for the trial only."""
    name, _, domain = email.partition("@")
    if domain in GMAIL:
        name = name.partition("+")[0].replace(".", "")
        domain = GMAIL[0]
    return f"{name}@{domain}"


def lock_device(conn: psycopg.Connection, device_hash: str) -> None:
    """Until the end of the transaction: logins of one device go one by one."""
    conn.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s, 4172))", (device_hash,)
    )


def claim_trial(
    conn: psycopg.Connection, key: bytes, user_id: int, email: str, device_hash: str
) -> bool:
    """Give a new account its trial week, unless the device or address had one."""
    mac = keyed(key, "trial", same_mailbox(email))
    # Two new accounts of one mailbox on two devices go one by one.
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 4173))", (mac,))
    had = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM trial_claims WHERE (email_mac = %s "
        "OR device_hash = %s) AND claimed_at > now() - interval '90 days')",
        (mac, device_hash),
    ).fetchone()[0]
    if had:
        return False
    conn.execute(
        "INSERT INTO trial_claims (email_mac, device_hash) VALUES (%s, %s)",
        (mac, device_hash),
    )
    conn.execute("UPDATE users SET trial_eligible = true WHERE id = %s", (user_id,))
    return True


def _revoke(conn: psycopg.Connection, devices: list[int], *, swapped: bool) -> None:
    conn.execute(
        "UPDATE devices SET revoked_at = now(), swapped = %s WHERE id = ANY (%s)",
        (swapped, devices),
    )
    conn.execute(
        "UPDATE sessions SET revoked_at = now() "
        "WHERE device_id = ANY (%s) AND revoked_at IS NULL",
        (devices,),
    )


def register(
    conn: psycopg.Connection, user_id: int, device_hash: str, limits: plans.Limits
) -> int:
    """The device row of this login. Call inside a transaction.

    Raises DeviceRefused, and then the transaction must be rolled back.
    """
    lock_device(conn, device_hash)
    conn.execute("SELECT 1 FROM users WHERE id = %s FOR UPDATE", (user_id,))

    known = conn.execute(
        "UPDATE devices SET last_seen_at = now() WHERE user_id = %s "
        "AND device_hash = %s AND revoked_at IS NULL RETURNING id",
        (user_id, device_hash),
    ).fetchone()
    if known:
        return known[0]

    others = conn.execute(
        "SELECT count(DISTINCT user_id) FROM devices "
        "WHERE device_hash = %s AND user_id <> %s",
        (device_hash, user_id),
    ).fetchone()[0]
    if others >= MAX_ACCOUNTS_PER_DEVICE:
        raise DeviceRefused("device_accounts_limit")

    active = [
        row[0]
        for row in conn.execute(
            "SELECT id FROM devices WHERE user_id = %s AND revoked_at IS NULL "
            "ORDER BY last_seen_at, id",
            (user_id,),
        )
    ]
    surplus = len(active) - limits.devices_max + 1
    if surplus > 0:
        swaps, oldest = conn.execute(
            "SELECT count(*), min(revoked_at) FROM devices WHERE user_id = %s "
            "AND swapped AND revoked_at > now() - %s",
            (user_id, SWAP_WINDOW),
        ).fetchone()
        if swaps >= limits.device_swaps_week:
            raise DeviceRefused(
                "device_limit", oldest + SWAP_WINDOW if oldest else None
            )
        _revoke(conn, active[:surplus], swapped=True)

    return conn.execute(
        "INSERT INTO devices (user_id, device_hash) VALUES (%s, %s) RETURNING id",
        (user_id, device_hash),
    ).fetchone()[0]


def reset(conn: psycopg.Connection, user_id: int) -> int:
    """Support: forget every device and every swap of a user. Return how many."""
    with conn.transaction():
        active = [
            row[0]
            for row in conn.execute(
                "SELECT id FROM devices WHERE user_id = %s AND revoked_at IS NULL",
                (user_id,),
            )
        ]
        _revoke(conn, active, swapped=False)
        conn.execute("UPDATE devices SET swapped = false WHERE user_id = %s", (user_id,))
    return len(active)
