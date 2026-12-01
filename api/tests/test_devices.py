"""Devices, the trial week, plans and the support commands (0009 P2). SYNTHETIC."""

from datetime import timedelta

import pytest

pytest.importorskip("PIL")
pytest.importorskip("imagehash")

from account_helpers import (  # noqa: E402
    KEY,
    FakeLimiter,
    Mailbox,
    login,
    new_client,
    overrides,
)

from lguitou_api.accounts import admin, devices, plans  # noqa: E402
from lguitou_api.accounts import api as accounts  # noqa: E402
from lguitou_api.main import app  # noqa: E402

EMAIL = "seller@example.test"


@pytest.fixture
def mailbox():
    return Mailbox()


@pytest.fixture
def wired(monkeypatch, db, connect, mailbox):
    monkeypatch.setenv("ACCOUNTS", "on")
    monkeypatch.setenv("AUTH_HMAC_KEY", KEY)
    app.dependency_overrides.update(overrides(connect, mailbox, FakeLimiter()))
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def phone(wired, db, mailbox):
    """Log in from a browser, a new one unless given. Return (browser, answer)."""

    def sign_in(email=EMAIL, client=None):
        client = client or new_client()
        # The limits of codes are tested elsewhere.
        db.execute("DELETE FROM otp_codes")
        app.dependency_overrides[accounts.limiter] = lambda: FakeLimiter()
        return client, login(client, mailbox, email)

    return sign_in


def signed_in(client) -> bool:
    return client.get("/auth/me").json()["user"] is not None


def user_id(db, email=EMAIL) -> int:
    return db.execute("SELECT id FROM users WHERE email = %s", (email,)).fetchone()[0]


def code_of(answer) -> str:
    return answer.json()["detail"]["code"]


# --- Devices --------------------------------------------------------------------


def test_the_device_cookie_is_kept_and_only_its_keyed_form_stored(phone, db):
    client, answer = phone()
    assert answer.status_code == 200
    device = client.cookies[accounts.DEVICE_COOKIE]
    stored = db.execute("SELECT device_hash FROM devices").fetchone()[0]
    assert stored == devices.keyed(KEY.encode(), "device", device) != device
    client.post("/auth/logout")
    assert client.cookies[accounts.DEVICE_COOKIE] == device
    phone(client=client)
    assert db.execute("SELECT count(*) FROM devices").fetchone()[0] == 1


def test_a_free_account_moves_to_a_second_device_once_a_week(phone, db):
    first, _ = phone()
    second, answer = phone()
    # The swap: the first phone is out at once.
    assert answer.status_code == 200
    assert signed_in(second) and not signed_in(first)

    third, answer = phone()
    assert answer.status_code == 403 and code_of(answer) == "device_limit"
    available = answer.json()["detail"]["available_at"]
    swapped = db.execute(
        "SELECT revoked_at FROM devices WHERE swapped"
    ).fetchone()[0]
    assert available == (swapped + timedelta(days=7)).isoformat()
    # The refusal changed nothing, and no cookie was given.
    assert signed_in(second) and not signed_in(third)
    assert accounts.COOKIE not in third.cookies
    # The phone that has the account stays welcome.
    assert phone(client=second)[1].status_code == 200

    db.execute("UPDATE devices SET revoked_at = now() - interval '7 days 1 second' "
               "WHERE swapped")
    assert phone(client=third)[1].status_code == 200
    assert signed_in(third) and not signed_in(second)


def test_a_pro_account_has_two_devices_but_one_session(phone, db):
    first, _ = phone()
    admin.grant(db, user_id(db), "pro", 30)
    second, answer = phone()
    assert answer.status_code == 200
    # Two devices are kept, one of them signed in at a time.
    live = "SELECT count(*) FROM devices WHERE revoked_at IS NULL"
    assert db.execute(live).fetchone()[0] == 2
    assert signed_in(second) and not signed_in(first)
    # Coming back to the first one is not a swap.
    assert phone(client=first)[1].status_code == 200
    assert db.execute("SELECT count(*) FROM devices WHERE swapped").fetchone()[0] == 0


def test_one_device_carries_two_accounts(phone, db):
    shared, answer = phone("one@example.test")
    assert answer.status_code == 200
    assert phone("two@example.test", shared)[1].status_code == 200
    answer = phone("three@example.test", shared)[1]
    assert code_of(answer) == "device_accounts_limit"
    # No account was made by the refused login, and no trial used up.
    assert db.execute("SELECT count(*) FROM users").fetchone()[0] == 2
    assert db.execute("SELECT count(*) FROM trial_claims").fetchone()[0] == 1
    # The two accounts of the device stay welcome.
    assert phone("one@example.test", shared)[1].status_code == 200


def test_support_can_forget_the_devices(phone, db):
    phone()
    second, _ = phone()
    assert devices.reset(db, user_id(db)) == 1
    assert not signed_in(second)
    assert phone()[1].status_code == 200
    assert phone()[1].status_code == 200


# --- Trial week -----------------------------------------------------------------


def trial(db, email) -> bool:
    return db.execute(
        "SELECT trial_eligible FROM users WHERE email = %s", (email,)
    ).fetchone()[0]


def test_a_new_account_gets_seven_days(phone, db):
    phone()
    user = user_id(db)
    created = db.execute("SELECT created_at FROM users").fetchone()[0]
    before = plans.current_plan(db, user, created + timedelta(days=7, seconds=-1))
    after = plans.current_plan(db, user, created + timedelta(days=7))
    assert before.trial_until == created + timedelta(days=7)
    assert after.trial_until is None
    during, later = plans.access(before), plans.access(after)
    assert (during.offers_per_search, during.comparison, during.today_limit) == (
        None, True, None,
    )
    assert not during.similar_products and not during.today_filters
    assert (later.offers_per_search, later.comparison, later.today_limit) == (
        3, False, 10,
    )
    # The counters are those of the free plan during the week too.
    assert before.limits == after.limits
    assert before.limits.photo_week == 20 and before.limits.saved_max == 10


@pytest.mark.parametrize(
    "first, again",
    [
        (EMAIL, EMAIL),
        ("my.name@gmail.com", "myname+shop@googlemail.com"),
    ],
)
def test_deleting_the_account_does_not_give_a_new_week(phone, db, first, again):
    client, _ = phone(first)
    assert trial(db, first)
    client.post("/auth/account/delete", json={"confirm": "delete"})
    # A new browser: only the address says it is the same person.
    assert phone(again)[1].json()["new_account"] is True
    assert not trial(db, again)


def test_one_device_gives_one_week(phone, db):
    shared, _ = phone("one@example.test")
    phone("two@example.test", shared)
    assert trial(db, "one@example.test") and not trial(db, "two@example.test")


def test_other_domains_keep_their_dots(phone, db):
    phone("a.b@example.test")
    phone("ab@example.test")
    assert trial(db, "ab@example.test")


def test_what_is_kept_for_the_trial_names_nobody(phone, db):
    phone()
    row = db.execute("SELECT email_mac, device_hash FROM trial_claims").fetchone()
    assert EMAIL not in row[0] and len(row[0]) == 64 and len(row[1]) == 64


# --- Plans ----------------------------------------------------------------------


def test_a_granted_plan_starts_now_and_ends(phone, db):
    phone()
    user = user_id(db)
    subscription, starts, ends = admin.grant(db, user, "debutant", 30)
    assert ends - starts == timedelta(days=30)
    plan = plans.current_plan(db, user, starts)
    assert (plan.code, plan.subscription_id, plan.anchor) == (
        "debutant", subscription, starts,
    )
    assert plan.limits.photo_week == 150 and plan.trial_until is None
    assert plans.current_plan(db, user, ends - timedelta(seconds=1)).code == "debutant"
    assert plans.current_plan(db, user, ends).code == "free"


def test_the_same_plan_again_follows_the_running_one(phone, db):
    phone()
    user = user_id(db)
    first = admin.grant(db, user, "debutant", 30)
    second = admin.grant(db, user, "debutant", 90)
    assert second[1] == first[2]
    # Until then the running one counts.
    assert plans.current_plan(db, user).subscription_id == first[0]
    assert plans.current_plan(db, user, second[1]).subscription_id == second[0]


def test_another_plan_replaces_at_once(phone, db):
    phone()
    user = user_id(db)
    admin.grant(db, user, "debutant", 90)
    _, starts, _ = admin.grant(db, user, "pro", 30)
    plan = plans.current_plan(db, user, starts)
    assert plan.code == "pro" and plan.limits.similar_products
    assert plans.current_plan(db, user, starts + timedelta(days=31)).code == "free"


def test_the_commands(phone, db, test_database, monkeypatch, capsys):
    phone()
    monkeypatch.setattr(admin, "database_url", lambda: test_database)
    assert admin.main(["grant", EMAIL.upper(), "business", "90"]) == 0
    assert admin.main(["show", EMAIL]) == 0
    assert "plan=business" in capsys.readouterr().out
    assert admin.main(["reset-devices", EMAIL]) == 0
    assert "1 device(s)" in capsys.readouterr().out
    assert admin.main(["show", "nobody@example.test"]) == 1
