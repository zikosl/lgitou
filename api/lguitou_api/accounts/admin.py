"""Support and testing commands, on the machine that holds the database.

    python -m lguitou_api.accounts.admin show EMAIL
    python -m lguitou_api.accounts.admin reset-devices EMAIL
    python -m lguitou_api.accounts.admin quote EMAIL pro 90
    python -m lguitou_api.accounts.admin add-seat OWNER_EMAIL MEMBER_EMAIL
    python -m lguitou_api.accounts.admin remove-seat OWNER_EMAIL MEMBER_EMAIL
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

from lguitou_api.accounts import billing, devices, otp, plans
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
        price, founder, locked_at = None, False, None
        if paid:
            # One payment at a time: the 300th founding place is given once.
            conn.execute("SELECT pg_advisory_xact_lock(hashtext('founding'))")
            found = billing.quote(conn, user_id, plan_code, days)
            if found is None:
                raise AdminError(f"no price for {plan_code} {days} days")
            price, founder, locked_at = found.price_id, found.founder, found.locked_at
        # A seat in someone else's plan is left; their plan is not touched.
        conn.execute(
            "DELETE FROM subscription_members m USING subscriptions s "
            "WHERE s.id = m.subscription_id AND m.user_id = %s "
            "AND s.owner_user_id IS DISTINCT FROM %s AND s.ends_at > now()",
            (user_id, user_id),
        )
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
            "accounts, source, price_id, duration_days, founder, price_locked_at, "
            "starts_at, ends_at) VALUES "
            "(%s, %s, %s, %s, %s, %s, %s, %s, %s, greatest(now(), %s), now()) "
            "RETURNING id, starts_at, ends_at",
            (user_id, plan_code, terms[0], terms[1], "paid" if paid else "grant",
             price, days, founder, locked_at, running[0]),
        ).fetchone()
        conn.execute(
            "INSERT INTO subscription_members (subscription_id, seat_no, accounts, "
            "user_id) VALUES (%s, 1, %s, %s)",
            (subscription, terms[1], user_id),
        )
        # The team of a renewed plan comes along: same seats, same end date.
        conn.execute(
            "INSERT INTO subscription_members (subscription_id, seat_no, accounts, "
            "user_id) SELECT %(new)s, m.seat_no, %(accounts)s, m.user_id "
            "FROM subscription_members m WHERE m.user_id <> %(owner)s "
            "AND m.seat_no BETWEEN 2 AND %(accounts)s AND m.subscription_id = ("
            "SELECT id FROM subscriptions WHERE owner_user_id = %(owner)s "
            "AND plan_code = %(plan)s AND id <> %(new)s "
            "AND coalesce(cancelled_at, ends_at) >= now() - %(grace)s "
            "ORDER BY ends_at DESC LIMIT 1)",
            {"new": subscription, "accounts": terms[1], "owner": user_id,
             "plan": plan_code, "grace": billing.RENEWAL_GRACE},
        )
    return subscription, starts, ends


def add_seat(conn: psycopg.Connection, owner_id: int, member_id: int) -> int:
    """Give a team account a seat of the owner's running plan(s). Return seat no."""
    with conn.transaction():
        conn.execute(
            "SELECT 1 FROM users WHERE id IN (%s, %s) ORDER BY id FOR UPDATE",
            (owner_id, member_id),
        )
        running = conn.execute(
            "SELECT id, accounts FROM subscriptions WHERE owner_user_id = %s "
            "AND accounts > 1 AND cancelled_at IS NULL AND ends_at > now() "
            "ORDER BY starts_at",
            (owner_id,),
        ).fetchall()
        if not running:
            raise AdminError("the owner has no running team plan")
        if conn.execute(
            "SELECT 1 FROM subscription_members m JOIN subscriptions s "
            "ON s.id = m.subscription_id WHERE m.user_id = %s "
            "AND s.cancelled_at IS NULL AND s.ends_at > now()",
            (member_id,),
        ).fetchone():
            raise AdminError("this account already has a running plan")
        taken = {
            row[0]
            for row in conn.execute(
                "SELECT seat_no FROM subscription_members "
                "WHERE subscription_id = ANY(%s)",
                ([row[0] for row in running],),
            )
        }
        free = [n for n in range(2, running[0][1] + 1) if n not in taken]
        if not free:
            raise AdminError("no free seat")
        for subscription, accounts in running:
            conn.execute(
                "INSERT INTO subscription_members (subscription_id, seat_no, "
                "accounts, user_id) VALUES (%s, %s, %s, %s)",
                (subscription, free[0], accounts, member_id),
            )
    return free[0]


def remove_seat(conn: psycopg.Connection, owner_id: int, member_id: int) -> int:
    """Take a team seat back. Return how many running periods it was in."""
    if owner_id == member_id:
        raise AdminError("the owner keeps their seat")
    return conn.execute(
        "DELETE FROM subscription_members m USING subscriptions s "
        "WHERE s.id = m.subscription_id AND s.owner_user_id = %s "
        "AND m.user_id = %s AND s.ends_at > now()",
        (owner_id, member_id),
    ).rowcount


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m lguitou_api.accounts.admin")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("show", "reset-devices"):
        commands.add_parser(name).add_argument("email")
    # "quote": the amount to ask for and to check on the receipt.
    for name in ("quote", "grant", "activate"):
        give = commands.add_parser(name)
        give.add_argument("email")
        give.add_argument("plan", choices=("debutant", "pro", "business"))
        give.add_argument("days", type=int, choices=(30, 90))
    for name in ("add-seat", "remove-seat"):
        seat = commands.add_parser(name)
        seat.add_argument("email", help="the owner of the team plan")
        seat.add_argument("member", help="an account that already signed in once")
    args = parser.parse_args(argv)

    try:
        with psycopg.connect(
            database_url(), autocommit=True, connect_timeout=10
        ) as conn:
            user = find_user(conn, args.email)
            if args.command == "reset-devices":
                print(f"admin: {devices.reset(conn, user)} device(s) forgotten")
            elif args.command == "add-seat":
                number = add_seat(conn, user, find_user(conn, args.member))
                print(f"admin: seat {number} given")
            elif args.command == "remove-seat":
                count = remove_seat(conn, user, find_user(conn, args.member))
                print(f"admin: seat removed from {count} period(s)")
            elif args.command == "quote":
                found = billing.quote(conn, user, args.plan, args.days)
                if found is None:
                    raise AdminError(f"no price for {args.plan} {args.days} days")
                print(f"admin: {args.plan} {args.days} days = {found.price_dzd} DA"
                      f"{' (founding lock)' if found.locked_at else ''}")
            elif args.command in ("grant", "activate"):
                give_plan = grant if args.command == "grant" else activate
                subscription, starts, ends = give_plan(
                    conn, user, args.plan, args.days
                )
                paid = conn.execute(
                    "SELECT p.price_dzd, s.price_locked_at FROM subscriptions s "
                    "JOIN plan_prices p ON p.id = s.price_id WHERE s.id = %s",
                    (subscription,),
                ).fetchone()
                cost = "" if paid is None else (
                    f" at {paid[0]} DA{' (founding lock)' if paid[1] else ''}"
                )
                print(f"admin: {args.plan} from {starts:%Y-%m-%d %H:%M %Z} "
                      f"to {ends:%Y-%m-%d %H:%M %Z}{cost}")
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
