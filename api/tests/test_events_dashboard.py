"""Events endpoint and dashboard (task 18). SYNTHETIC."""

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

from lguitou_api import dashboard  # noqa: E402
from lguitou_api.accounts import events  # noqa: E402
from lguitou_api.main import app  # noqa: E402


@pytest.fixture
def mailbox():
    return Mailbox()


@pytest.fixture
def limiter():
    return FakeLimiter()


@pytest.fixture
def wired(monkeypatch, db, connect, mailbox, limiter):
    monkeypatch.setenv("ACCOUNTS", "on")
    monkeypatch.setenv("AUTH_HMAC_KEY", KEY)
    app.dependency_overrides.update(overrides(connect, mailbox, limiter))
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client(wired, mailbox):
    browser = new_client()
    assert login(browser, mailbox).status_code == 200
    return browser


def post(client, name="quota_wall_seen", **props):
    return client.post("/events", json={"name": name, "props": props})


def rows(db):
    return db.execute("SELECT user_id, device_id, name, props FROM events").fetchall()


def test_event_is_recorded_with_session_and_device(client, db):
    assert post(client, kind="photo", window="week").status_code == 204

    ((user, device, name, props),) = rows(db)
    assert user is not None and device is not None
    assert name == "quota_wall_seen"
    assert props == {"kind": "photo", "window": "week"}


def test_every_listed_name_is_accepted(client, db):
    for name in events.NAMES:
        assert post(client, name).status_code == 204
    assert len(rows(db)) == len(events.NAMES)


def test_unknown_name_is_422(client, db):
    assert post(client, "page_view").status_code == 422
    assert rows(db) == []


@pytest.mark.parametrize(
    "props",
    [
        {"email": "a@b.test"},
        {"phone": "+213550000000"},
        {"kind": "free text"},
        {"days": 31},
        {"days": True},
        {"plan": ["pro"]},
        {"where": "x" * 2000},
    ],
)
def test_props_outside_the_whitelist_are_422(client, db, props):
    assert client.post(
        "/events", json={"name": "plan_view", "props": props}
    ).status_code == 422
    assert rows(db) == []


def test_without_session_or_device_it_is_401(wired, db):
    anonymous = new_client()
    assert post(anonymous).status_code == 401
    assert rows(db) == []


def test_known_device_cookie_works_after_logout(client, db):
    assert client.post("/auth/logout").status_code == 204
    assert post(client, "plan_view").status_code == 204
    ((user, device, name, _),) = rows(db)
    assert user is not None and device is not None and name == "plan_view"


@pytest.mark.parametrize(
    "origin", ["http://127.0.0.1:3100", "http://localhost:3100"]
)
def test_local_web_on_3100_is_accepted_without_allowed_origins(
    client, db, monkeypatch, origin
):
    # 3000 is taken on the dev PC: the web runs on 3100.
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    sent = client.post(
        "/events", json={"name": "plan_view"}, headers={"Origin": origin}
    )
    assert sent.status_code == 204
    assert len(rows(db)) == 1


def test_wrong_origin_is_refused(client, db):
    refused = client.post(
        "/events",
        json={"name": "plan_view"},
        headers={"Origin": "https://evil.example"},
    )
    assert refused.status_code == 403
    assert rows(db) == []


def test_rate_limit_per_user(client, db):
    for _ in range(events.PER_MINUTE):
        assert post(client).status_code == 204
    assert post(client).status_code == 429
    assert len(rows(db)) == events.PER_MINUTE


def test_redis_down_lets_events_pass(client, db, limiter):
    limiter.down = True
    assert post(client).status_code == 204
    assert len(rows(db)) == 1


def test_accounts_off_is_a_noop_204(monkeypatch, db, connect):
    monkeypatch.setenv("ACCOUNTS", "off")
    app.dependency_overrides.update(overrides(connect, Mailbox(), FakeLimiter()))
    try:
        answer = new_client().post("/events", json={"name": "plan_view"})
    finally:
        app.dependency_overrides.clear()
    assert answer.status_code == 204
    assert rows(db) == []


def test_deleting_the_account_erases_its_events(client, db):
    post(client)
    done = client.post("/auth/account/delete", json={"confirm": "delete"})
    assert done.status_code == 204
    assert rows(db) == []


def test_database_refuses_big_or_unknown_events(db):
    user = db.execute("INSERT INTO users (email) VALUES ('a@b.test') RETURNING id")
    uid = user.fetchone()[0]
    with pytest.raises(Exception):
        db.execute("INSERT INTO events (user_id, name) VALUES (%s, 'x')", (uid,))
    with pytest.raises(Exception):
        db.execute(
            "INSERT INTO events (user_id, name, props) VALUES "
            "(%s, 'plan_view', jsonb_build_object('k', repeat('a', 2000)))",
            (uid,),
        )


# --- dashboard ---------------------------------------------------------------


def add_search(db, kind, query, tier, user=None, ago="0 days"):
    db.execute(
        "INSERT INTO searches (user_id, kind, query_text, best_tier, results_count, "
        "created_at) VALUES (%s, %s, %s, %s, %s, now() - %s::interval)",
        (user, kind, query, tier, 0 if tier == 5 else 3, ago),
    )


def add_user(db, email, ago="0 days") -> int:
    return db.execute(
        "INSERT INTO users (email, created_at) VALUES (%s, now() - %s::interval) "
        "RETURNING id",
        (email, ago),
    ).fetchone()[0]


def test_dashboard_on_an_empty_database_does_not_fail(db):
    out = dashboard.report(db, 7)

    assert "match rate (tier 1-2): -" in out
    assert "none" in out


def test_dashboard_rates_and_privacy_of_queries(db):
    one, two = add_user(db, "a@b.test"), add_user(db, "c@d.test")
    add_search(db, "name", "شنطة", 1, one)
    add_search(db, "name", "شنطة", 2, two)
    add_search(db, "name", "Montre", 5, one)
    add_search(db, "name", "montre", 5, two)
    add_search(db, "name", "rare secret", 5, one)
    add_search(db, "photo", None, 3, one)

    out = dashboard.report(db, 7)

    assert "match rate (tier 1-2): 33%" in out
    assert "zero-result rate (tier 5): 50%" in out
    assert "2x شنطة" in out
    assert "2x montre" in out
    # Searched once: never shown. No email either.
    assert "rare secret" not in out
    assert "@" not in out


def test_search_outside_the_window_is_ignored(db):
    add_search(db, "name", "old", 5, ago="30 days")
    add_search(db, "name", "old", 5, ago="30 days")

    out = dashboard.report(db, 7)

    assert "old" not in out and "n=0" in out


def test_retention(db):
    stays = add_user(db, "a@b.test", "9 days")
    gone = add_user(db, "c@d.test", "9 days")
    add_user(db, "e@f.test", "0 days")  # too young for D1
    add_search(db, "name", "x", 1, stays, "8 days")  # D1
    add_search(db, "name", "x", 1, stays, "2 days")  # D7
    add_search(db, "name", "x", 1, gone, "9 days")  # same day only

    assert dashboard.retention(db, 7, 1) == (1, 2)
    assert dashboard.retention(db, 7, 7) == (1, 2)


def test_funnel_and_plans(db):
    one, two = add_user(db, "a@b.test"), add_user(db, "c@d.test")
    for user, name in (
        (one, "quota_wall_seen"),
        (one, "quota_wall_seen"),
        (two, "quota_wall_seen"),
        (one, "upgrade_whatsapp_click"),
    ):
        db.execute("INSERT INTO events (user_id, name) VALUES (%s, %s)", (user, name))

    out = dashboard.report(db, 7)

    assert "quota_wall_seen 3 / 2" in out
    assert "upgrade_whatsapp_click 1 / 1" in out
    assert "wall users 2 -> whatsapp click users 1 (50%)" in out
    assert "plans: free 2" in out


def test_main_rejects_bad_days(capsys):
    assert dashboard.main(["--days", "0"]) == 1
