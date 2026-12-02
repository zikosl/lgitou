"""Hand activation of a paid plan + the founding counter (0001). SYNTHETIC."""

from datetime import datetime, timezone

from account_helpers import KEY, FakeLimiter, Mailbox, new_client, overrides

from lguitou_api.accounts import admin, billing
from lguitou_api.main import app


def _user(db, email="seller@example.test"):
    db.execute("INSERT INTO users (email) VALUES (%s) ON CONFLICT DO NOTHING", (email,))
    return db.execute("SELECT id FROM users WHERE email = %s", (email,)).fetchone()[0]


def _price(db, sub):
    return db.execute(
        "SELECT p.price_dzd FROM subscriptions s JOIN plan_prices p "
        "ON p.id = s.price_id WHERE s.id = %s",
        (sub,),
    ).fetchone()[0]


def test_activate_is_paid_at_price_in_force(db):
    sub, starts, ends = admin.activate(db, _user(db), "pro", 30)
    assert db.execute(
        "SELECT source FROM subscriptions WHERE id = %s", (sub,)
    ).fetchone()[0] == "paid"
    assert _price(db, sub) == 1490
    assert (ends - starts).days == 30


def test_activate_90_days_price(db):
    sub, _, _ = admin.activate(db, _user(db), "debutant", 90)
    assert _price(db, sub) == 2590


def test_grant_stays_unpaid_and_not_counted(db):
    admin.grant(db, _user(db), "pro", 30)
    assert billing.founding_status(db).taken == 0


def test_counter_counts_people_not_renewals(db):
    a, b = _user(db), _user(db, "b@example.test")
    admin.activate(db, a, "pro", 30)
    admin.activate(db, a, "pro", 90)
    admin.activate(db, b, "debutant", 30)
    status = billing.founding_status(db)
    assert (status.taken, status.limit, status.open) == (2, 300, True)


def test_closed_after_deadline(db):
    admin.activate(db, _user(db), "pro", 30)
    late = datetime(2027, 4, 1, 0, 5, tzinfo=timezone.utc)  # 01:05 Algiers, 1 April
    assert billing.founding_status(db, now=late).open is False
    last = datetime(2027, 3, 31, 22, 0, tzinfo=timezone.utc)  # 23:00 Algiers
    assert billing.founding_status(db, now=last).open is True


def test_endpoint_public(monkeypatch, db, connect):
    monkeypatch.setenv("ACCOUNTS", "on")
    monkeypatch.setenv("AUTH_HMAC_KEY", KEY)
    app.dependency_overrides.update(overrides(connect, Mailbox(), FakeLimiter()))
    try:
        r = new_client().get("/auth/founding")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200
    assert r.json() == {"open": True, "taken": 0, "limit": 300, "until": "2027-03-31"}
