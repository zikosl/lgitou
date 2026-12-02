"""Support and testing commands, on the machine that holds the database.

    python -m lguitou_api.accounts.admin show EMAIL
    python -m lguitou_api.accounts.admin reset-devices EMAIL
    python -m lguitou_api.accounts.admin grant EMAIL pro 30
    python -m lguitou_api.accounts.admin activate EMAIL pro 90

"grant" gives a plan without payment (source = 'grant'). "activate" is for a
payment checked by hand (CCP / BaridiMob receipt): source = 'paid', at the price
in force today. For both, the same plan again starts when the running one ends;
another plan replaces it at once.
"""

import argparse
import sys
from datetime import datetime

import psycopg

from lguitou_api.accounts import devices, otp, plans
from lguitou_api.config import database_url


class AdminError(Exception):
    pass


def find_user(conn: psycopg.Connection, raw: str) -> int:
    email = otp.normalize_email(raw)
    row = conn.execute("SELECT id FROM users WHERE email = %s", (email,)).fetchone()
    if row is None:
        raise AdminError(f"no account for {raw!r}")
    return row[0]


def grant(
    conn: psycopg.Connection, user_id: int, plan_code: str, days: int
) -> tuple[int, datetime, datetime]:
    """Free plan, no payment. Return (subscription id, start, end)."""
    return _give(conn, user_id, plan_code, days, paid=False)


def activate(
    conn: psycopg.Connection, user_id: int, plan_code: str, days: int
) -> tuple[int, datetime, datetime]:
    """Paid plan, at the price in force. Return (subscription id, start, end)."""
    return _give(conn, user_id, plan_code, days, paid=True)


def _give(
    conn: psycopg.Connection, user_id: int, plan_code: str, days: int, paid: bool
) -> tuple[int, datetime, datetime]:
    with conn.transaction():
        conn.execute("SELECT 1 FROM users WHERE id = %s FOR UPDATE", (user_id,))
        terms = conn.execute(
            "SELECT id, accounts FROM plan_entitlements "
            "WHERE plan_code = %s AND effective_from <= now() "
            "ORDER BY version DESC LIMIT 1",
            (plan_code,),
        ).fetchone()
        if terms is None or plan_code == "free":
            raise AdminError(f"{plan_code!r} is not a plan that can be granted")
        price = None
        if paid:
            row = conn.execute(
                "SELECT id FROM plan_prices WHERE plan_code = %s "
                "AND duration_days = %s AND effective_from <= now() "
                "ORDER BY version DESC LIMIT 1",
                (plan_code, days),
            ).fetchone()
            if row is None:
                raise AdminError(f"no price for {plan_code} {days} days")
            price = row[0]
        mine = (
            "FROM subscriptions s JOIN subscription_members m "
            "ON m.subscription_id = s.id WHERE m.user_id = %s "
            "AND s.cancelled_at IS NULL AND s.ends_at > now()"
        )
        # Another plan stops now.
        conn.execute(
            "UPDATE subscriptions SET cancelled_at = now() WHERE id IN "
            f"(SELECT s.id {mine} AND s.plan_code <> %s)",
            (user_id, plan_code),
        )
        # The same plan goes on after the running period: no day is lost.
        running = conn.execute(f"SELECT max(s.ends_at) {mine}", (user_id,)).fetchone()
        subscription, starts, ends = conn.execute(
            "INSERT INTO subscriptions (owner_user_id, plan_code, entitlements_id, "
            "accounts, source, price_id, duration_days, starts_at, ends_at) VALUES "
            "(%s, %s, %s, %s, %s, %s, %s, greatest(now(), %s), now()) "
            "RETURNING id, starts_at, ends_at",
            (user_id, plan_code, terms[0], terms[1], "paid" if paid else "grant",
             price, days, running[0]),
        ).fetchone()
        conn.execute(
            "INSERT INTO subscription_members (subscription_id, seat_no, accounts, "
            "user_id) VALUES (%s, 1, %s, %s)",
            (subscription, terms[1], user_id),
        )
    return subscription, starts, ends


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m lguitou_api.accounts.admin")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("show", "reset-devices"):
        commands.add_parser(name).add_argument("email")
    for name in ("grant", "activate"):
        give = commands.add_parser(name)
        give.add_argument("email")
        give.add_argument("plan", choices=("debutant", "pro", "business"))
        give.add_argument("days", type=int, choices=(30, 90))
    args = parser.parse_args(argv)

    try:
        with psycopg.connect(
            database_url(), autocommit=True, connect_timeout=10
        ) as conn:
            user = find_user(conn, args.email)
            if args.command == "reset-devices":
                print(f"admin: {devices.reset(conn, user)} device(s) forgotten")
            elif args.command in ("grant", "activate"):
                give_plan = grant if args.command == "grant" else activate
                _, starts, ends = give_plan(conn, user, args.plan, args.days)
                print(f"admin: {args.plan} from {starts:%Y-%m-%d %H:%M %Z} "
                      f"to {ends:%Y-%m-%d %H:%M %Z}")
            else:
                plan = plans.current_plan(conn, user)
                count = conn.execute(
                    "SELECT count(*) FROM devices "
                    "WHERE user_id = %s AND revoked_at IS NULL",
                    (user,),
                ).fetchone()[0]
                until = plan.ends_at or plan.trial_until
                print(
                    f"admin: plan={plan.code} "
                    f"{'trial ' if plan.trial_until else ''}"
                    f"{f'until {until:%Y-%m-%d %H:%M %Z} ' if until else ''}"
                    f"devices={count}"
                )
    except (AdminError, psycopg.Error, RuntimeError) as error:
        print(f"admin: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
