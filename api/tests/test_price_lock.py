"""Founding price lock at renewal (0001) and the public price list. SYNTHETIC."""

import psycopg
import pytest
from account_helpers import KEY, FakeLimiter, Mailbox, login, new_client, overrides

from lguitou_api.accounts import admin, billing
from lguitou_api.main import app


def _user(db, email="seller@example.test"):
    db.execute("INSERT INTO users (email) VALUES (%s) ON CONFLICT DO NOTHING", (email,))
    return db.execute("SELECT id FROM users WHERE email = %s", (email,)).fetchone()[0]


def _sold(db, sub):
    return db.execute(
        "SELECT p.price_dzd, s.founder, s.price_locked_at IS NOT NULL "
        "FROM subscriptions s JOIN plan_prices p ON p.id = s.price_id WHERE s.id = %s",
        (sub,),
    ).fetchone()


def _new_price(db, plan, days, dzd):
    """A new price version in force now. The notice period is a database rule, so
    the stamp trigger is set aside to build a price that already took effect."""
    db.execute("ALTER TABLE plan_prices DISABLE TRIGGER plan_prices_stamp")
    try:
        db.execute(
            "INSERT INTO plan_prices (plan_code, duration_days, version, price_dzd, "
            "announced_at, effective_from) SELECT %s, %s, max(version) + 1, %s, "
            "now() - interval '16 days', now() FROM plan_prices "
            "WHERE plan_code = %s AND duration_days = %s",
            (plan, days, dzd, plan, days),
        )
    finally:
        db.execute("ALTER TABLE plan_prices ENABLE TRIGGER plan_prices_stamp")


def _past_payment(db, user, plan="pro", ended_days_ago=0, founder=True):
    """A 30-day payment that ended ``ended_days_ago`` days ago."""
    db.execute(
        "INSERT INTO subscriptions (owner_user_id, plan_code, entitlements_id, "
        "accounts, source, price_id, duration_days, founder, price_locked_at, "
        "activated_at, starts_at, ends_at) "
        "SELECT %(user)s, e.plan_code, e.id, e.accounts, 'paid', p.id, 30, "
        "%(founder)s, CASE WHEN %(founder)s THEN t.at END, t.at, t.at, t.at "
        "FROM plan_entitlements e JOIN plan_prices p ON p.plan_code = e.plan_code "
        "AND p.duration_days = 30 AND p.version = 1, "
        "(SELECT now() - make_interval(days => 30 + %(ago)s) AS at) t "
        "WHERE e.plan_code = %(plan)s AND e.version = 1",
        {"user": user, "plan": plan, "ago": ended_days_ago, "founder": founder},
    )


@pytest.fixture
def old_prices(db):
    """Version 1 prices must have been in force when the past payments were made."""
    db.execute("ALTER TABLE plan_prices DISABLE TRIGGER USER")
    db.execute("UPDATE plan_prices SET effective_from = now() - interval '200 days'")
    db.execute("ALTER TABLE plan_prices ENABLE TRIGGER USER")
    return db


def test_first_payment_while_open_is_locked(db):
    sub, _, _ = admin.activate(db, _user(db), "pro", 30)
    assert _sold(db, sub) == (1490, True, True)


def test_founder_keeps_price_for_both_durations_after_a_raise(old_prices):
    db = old_prices
    user = _user(db)
    _past_payment(db, user, ended_days_ago=6)
    _new_price(db, "pro", 30, 1990)
    _new_price(db, "pro", 90, 5000)
    assert billing.quote(db, user, "pro", 30).price_dzd == 1490
    sub, _, _ = admin.activate(db, user, "pro", 90)
    assert _sold(db, sub) == (3890, True, True)
    # The public price did move.
    assert billing.quote(db, None, "pro", 30).price_dzd == 1990


def test_lock_lost_more_than_seven_days_after_the_end(old_prices):
    db = old_prices
    user = _user(db)
    _past_payment(db, user, ended_days_ago=8)
    _new_price(db, "pro", 30, 1990)
    sub, _, _ = admin.activate(db, user, "pro", 30)
    assert _sold(db, sub) == (1990, False, False)
    # And it does not come back with the next renewal.
    assert billing.quote(db, user, "pro", 30).founder is False


def test_early_renewals_keep_the_lock(old_prices):
    db = old_prices
    user = _user(db)
    admin.activate(db, user, "pro", 30)
    _new_price(db, "pro", 30, 1990)
    for _ in range(2):
        sub, _, _ = admin.activate(db, user, "pro", 30)
        assert _sold(db, sub) == (1490, True, True)


def test_late_payer_gets_no_lock(old_prices):
    db = old_prices
    user = _user(db)
    _past_payment(db, user, ended_days_ago=0, founder=False)
    _new_price(db, "pro", 30, 1990)
    sub, _, _ = admin.activate(db, user, "pro", 30)
    assert _sold(db, sub) == (1990, False, False)


def test_full_offer_gives_no_new_lock(db, monkeypatch):
    monkeypatch.setattr(billing, "FOUNDING_LIMIT", 1)
    admin.activate(db, _user(db), "pro", 30)
    sub, _, _ = admin.activate(db, _user(db, "late@example.test"), "pro", 30)
    assert _sold(db, sub) == (1490, False, False)


def test_other_plan_bought_after_closing_is_not_locked(old_prices, monkeypatch):
    db = old_prices
    user = _user(db)
    admin.activate(db, user, "pro", 30)
    monkeypatch.setattr(billing, "FOUNDING_LIMIT", 1)
    sub, _, _ = admin.activate(db, user, "business", 30)
    assert _sold(db, sub) == (3900, True, False)
    # Back to the locked plan, with no gap.
    _new_price(db, "pro", 30, 1990)
    assert billing.quote(db, user, "pro", 30).price_dzd == 1490


def test_a_lower_price_is_never_refused(old_prices):
    db = old_prices
    user = _user(db)
    admin.activate(db, user, "pro", 30)
    _new_price(db, "pro", 30, 1200)
    assert billing.quote(db, user, "pro", 30).price_dzd == 1200


def test_lock_columns_are_frozen(db):
    sub, _, _ = admin.activate(db, _user(db), "pro", 30)
    with pytest.raises(psycopg.errors.IntegrityConstraintViolation):
        db.execute("UPDATE subscriptions SET founder = false, price_locked_at = NULL "
                   "WHERE id = %s", (sub,))


def test_grant_is_never_a_founder(db):
    sub, _, _ = admin.grant(db, _user(db), "pro", 30)
    assert db.execute(
        "SELECT founder, price_locked_at FROM subscriptions WHERE id = %s", (sub,)
    ).fetchone() == (False, None)


def test_price_list_public_and_personal(monkeypatch, old_prices, connect):
    db = old_prices
    monkeypatch.setenv("ACCOUNTS", "on")
    monkeypatch.setenv("AUTH_HMAC_KEY", KEY)
    monkeypatch.delenv("WHATSAPP_NUMBER", raising=False)
    mailbox = Mailbox()
    app.dependency_overrides.update(overrides(connect, mailbox, FakeLimiter()))
    try:
        client = new_client()
        public = client.get("/auth/plans").json()
        assert [p["code"] for p in public["plans"]] == [
            "free", "debutant", "pro", "business",
        ]
        assert public["plans"][0]["prices"] == {}
        assert public["plans"][2]["prices"] == {"30": 1490, "90": 3890}
        assert (public["current"], public["preselected"], public["whatsapp"]) == (
            None, 30, None,
        )

        assert login(client, mailbox).status_code == 200
        user = _user(db)
        admin.activate(db, user, "pro", 30)
        _new_price(db, "pro", 30, 1990)
        mine = client.get("/auth/plans").json()
        assert mine["current"] == "pro" and mine["preselected"] == 90
        assert mine["plans"][2]["prices"]["30"] == 1490
        assert mine["plans"][2]["locked"] is True
        assert mine["plans"][1]["locked"] is False
        assert new_client().get("/auth/plans").json()["plans"][2]["prices"]["30"] == 1990
    finally:
        app.dependency_overrides.clear()
