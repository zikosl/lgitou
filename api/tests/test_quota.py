"""Weekly and monthly limits, and the hidden ones (0003, 0009 P4). SYNTHETIC."""

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

pytest.importorskip("PIL")
pytest.importorskip("imagehash")

from account_helpers import (  # noqa: E402
    KEY,
    ORIGIN,
    FakeLimiter,
    Mailbox,
    login,
    new_client,
    overrides,
)
from search_helpers import Catalog, FakeEmbedder, encoded, picture  # noqa: E402

from lguitou_api.accounts import admin, burst, plans, quota  # noqa: E402
from lguitou_api.accounts import api as accounts  # noqa: E402
from lguitou_api.main import app  # noqa: E402
from lguitou_api.search import api, images, text  # noqa: E402
from lguitou_api.search.textindex import index_titles  # noqa: E402

EMAIL = "seller@example.test"
# Monday 30 November 2026, 10:00 in Algiers.
SIGNUP = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)
SECOND = timedelta(seconds=1)


def algiers(*parts) -> datetime:
    return datetime(*parts, tzinfo=quota.ALGIERS)


@pytest.fixture
def user(db) -> int:
    return db.execute(
        "INSERT INTO users (email, created_at) VALUES (%s, %s) RETURNING id",
        (EMAIL, SIGNUP),
    ).fetchone()[0]


def plan_at(db, user, now) -> plans.Plan:
    return plans.current_plan(db, user, now)


def count(db, user, now, kind="photo", times=1) -> list[bool]:
    return [
        quota.count(db, user, plan_at(db, user, now), kind, now) for _ in range(times)
    ]


def used(db, user, now, kind="photo") -> quota.Usage:
    return quota.usage(db, user, plan_at(db, user, now), kind, now)


def seed_counter(db, user, now, kind="photo", *, week, month):
    """As if this much had been used in the periods of ``now``."""
    plan = plan_at(db, user, now)
    db.execute(
        "INSERT INTO usage_counters (user_id, kind, week_start, week_count, "
        "period_start, period_count, subscription_id) VALUES "
        "(%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (user_id, kind) DO UPDATE SET "
        "week_start = excluded.week_start, week_count = excluded.week_count, "
        "period_start = excluded.period_start, period_count = excluded.period_count, "
        "subscription_id = excluded.subscription_id",
        (
            user, kind, quota.week_start(now), week,
            quota.period_start(plan.anchor, now), month, plan.subscription_id,
        ),
    )


# --- Calendar -------------------------------------------------------------------


@pytest.mark.parametrize(
    "instant, sunday",
    [
        (algiers(2026, 12, 5, 23, 59, 59), "2026-11-29"),
        (algiers(2026, 12, 6, 0, 0), "2026-12-06"),
        # 23:00 UTC on Saturday is already Sunday in Algiers.
        (datetime(2026, 12, 5, 23, 0, tzinfo=timezone.utc), "2026-12-06"),
        (datetime(2026, 12, 5, 22, 59, tzinfo=timezone.utc), "2026-11-29"),
        (algiers(2026, 12, 12, 12, 0), "2026-12-06"),
    ],
)
def test_the_week_starts_on_sunday_in_algiers(instant, sunday):
    assert str(quota.week_start(instant)) == sunday


@pytest.mark.parametrize(
    "after, periods",
    [
        (timedelta(0), 0),
        (timedelta(days=30) - SECOND, 0),
        (timedelta(days=30), 1),
        (timedelta(days=60) - SECOND, 1),
        (timedelta(days=60), 2),
        (timedelta(days=95), 3),
    ],
)
def test_periods_of_thirty_days_from_the_anchor(after, periods):
    assert quota.period_start(SIGNUP, SIGNUP + after) == SIGNUP + periods * quota.PERIOD


# --- Limits of each plan ----------------------------------------------------------


LIMITS = {
    "free": (20, 50, 40, 100),
    "debutant": (150, 400, 500, 1200),
    "pro": (700, 2000, 2000, 5000),
    "business": (1400, 4000, 4000, 10000),
}


@pytest.mark.parametrize("code", LIMITS)
@pytest.mark.parametrize("kind", quota.KINDS)
def test_the_last_search_of_the_week_and_of_the_month(db, user, code, kind):
    if code != "free":
        admin.grant(db, user, code, 30)
        now = quota.database_now(db)
    else:
        now = SIGNUP + timedelta(days=1)
    week, month = LIMITS[code][:2] if kind == "photo" else LIMITS[code][2:]
    assert quota.limits_of(plan_at(db, user, now), kind) == (week, month)

    seed_counter(db, user, now, kind, week=week - 1, month=week - 1)
    assert count(db, user, now, kind, 2) == [True, False]
    assert used(db, user, now, kind).exhausted == "week"

    seed_counter(db, user, now, kind, week=0, month=month - 1)
    assert count(db, user, now, kind, 2) == [True, False]
    after = used(db, user, now, kind)
    assert (after.exhausted, after.month_used, after.week_used) == ("month", month, 1)


def test_a_plan_without_searches_counts_none(db, user, monkeypatch):
    monkeypatch.setattr(quota, "limits_of", lambda plan, kind: (0, 10))
    assert count(db, user, SIGNUP) == [False]
    assert db.execute("SELECT count(*) FROM usage_counters").fetchone()[0] == 0


def test_the_two_kinds_are_counted_apart(db, user):
    seed_counter(db, user, SIGNUP, "photo", week=20, month=20)
    assert count(db, user, SIGNUP, "photo") == [False]
    assert count(db, user, SIGNUP, "name") == [True]


# --- Resets -----------------------------------------------------------------------


def test_the_week_comes_back_on_sunday_and_the_month_does_not(db, user):
    saturday = algiers(2026, 12, 5, 23, 59, 59)
    seed_counter(db, user, saturday, week=20, month=20)
    assert count(db, user, saturday) == [False]
    assert used(db, user, saturday).week_resets_at == algiers(2026, 12, 6)

    sunday = algiers(2026, 12, 6, 0, 0)
    assert count(db, user, sunday) == [True]
    now = used(db, user, sunday)
    assert (now.week_used, now.month_used) == (1, 21)


@pytest.mark.parametrize("days", [30, 60, 90])
def test_the_month_comes_back_every_thirty_days_without_carry(db, user, days):
    reset = SIGNUP + timedelta(days=days)
    seed_counter(db, user, reset - SECOND, week=0, month=50)
    assert count(db, user, reset - SECOND) == [False]
    assert used(db, user, reset - SECOND).month_resets_at == reset
    assert count(db, user, reset) == [True]
    after = used(db, user, reset)
    # What was left over before is not added.
    assert (after.month_used, after.month_left) == (1, 49)


def test_a_new_month_inside_a_full_week_waits_for_sunday(db, user):
    # The 30 days end on Wednesday 30 December.
    before = SIGNUP + timedelta(days=30) - SECOND
    seed_counter(db, user, before, week=20, month=20)
    after = SIGNUP + timedelta(days=30)
    assert quota.week_start(before) == quota.week_start(after)
    assert count(db, user, after) == [False]
    assert used(db, user, after).month_used == 0


def test_a_long_absence(db, user):
    seed_counter(db, user, SIGNUP, week=20, month=50)
    later = SIGNUP + timedelta(days=65)
    now = used(db, user, later)
    assert (now.week_used, now.month_used) == (0, 0)
    assert now.month_resets_at == SIGNUP + timedelta(days=90)
    assert count(db, user, later) == [True]


def test_a_late_request_never_moves_the_counters_back(db, user):
    sunday = algiers(2026, 12, 6, 0, 0, 1)
    seed_counter(db, user, sunday, week=3, month=10)
    # Started just before midnight, written just after another one.
    assert count(db, user, algiers(2026, 12, 5, 23, 59, 59)) == [True]
    now = used(db, user, sunday)
    assert (now.week_used, now.month_used) == (4, 11)


# --- Change of plan -----------------------------------------------------------------


def test_activation_upgrade_and_expiry_start_from_zero(db, user):
    now = quota.database_now(db)
    seed_counter(db, user, now, week=20, month=50)
    assert used(db, user, now).exhausted == "month"

    _, starts, ends = admin.grant(db, user, "debutant", 30)
    assert (used(db, user, starts).week_used, used(db, user, starts).month_used) == (
        0, 0,
    )
    seed_counter(db, user, starts, week=150, month=300)

    _, upgraded, _ = admin.grant(db, user, "pro", 30)
    assert used(db, user, upgraded).month_used == 0
    assert count(db, user, upgraded) == [True]

    free_again = upgraded + timedelta(days=31)
    after = used(db, user, free_again)
    assert (after.month_limit, after.week_used, after.month_used) == (50, 0, 0)


def test_an_early_renewal_changes_nothing_before_it_starts(db, user):
    admin.grant(db, user, "debutant", 30)
    now = quota.database_now(db)
    assert count(db, user, now, times=3) == [True] * 3
    _, starts, _ = admin.grant(db, user, "debutant", 90)
    now = quota.database_now(db)
    assert used(db, user, now).month_used == 3
    assert used(db, user, starts).month_used == 0


def test_ninety_days_are_three_periods(db, user):
    _, starts, ends = admin.grant(db, user, "debutant", 90)
    for day in (0, 30, 60):
        at = starts + timedelta(days=day)
        found = used(db, user, at)
        assert (found.month_used, found.month_limit) == (0, 400)
        assert found.month_resets_at == min(at + quota.PERIOD, ends)
        seed_counter(db, user, at, week=0, month=400)
        assert count(db, user, at) == [False]
    assert plan_at(db, user, ends).code == "free"


def test_the_month_shown_ends_with_the_plan(db, user):
    _, starts, ends = admin.grant(db, user, "debutant", 30)
    db.execute("UPDATE subscriptions SET extension_days = 2")
    later = starts + timedelta(days=31)
    # Days added as a remedy: a second, short period.
    assert used(db, user, later).month_resets_at == ends + timedelta(days=2)


# --- Searches sent together ---------------------------------------------------------


def together(connect, number, call):
    connections = [connect() for _ in range(number)]
    barrier = threading.Barrier(number)

    def run(conn):
        barrier.wait(timeout=30)
        return call(conn)

    with ThreadPoolExecutor(number) as pool:
        return list(pool.map(run, connections))


@pytest.mark.parametrize("already", [None, 19])
def test_counts_together_stop_at_the_limit(db, connect, user, already):
    """With no counter row yet, and with one search left."""
    now = SIGNUP + timedelta(days=1)
    if already is not None:
        seed_counter(db, user, now, week=already, month=already)
    plan = plan_at(db, user, now)
    number = 25
    answers = together(
        connect, number, lambda c: quota.count(c, user, plan, "photo", now)
    )
    assert sum(answers) == (20 if already is None else 1)
    assert used(db, user, now).week_used == 20


# --- Through the API ----------------------------------------------------------------


@pytest.fixture
def counters():
    return FakeLimiter()


@pytest.fixture
def mailbox():
    return Mailbox()


class Guesser:
    def guess(self, vector):
        return "beauty"


@pytest.fixture
def wired(monkeypatch, db, connect, mailbox, counters):
    monkeypatch.setenv("ACCOUNTS", "on")
    monkeypatch.setenv("AUTH_HMAC_KEY", KEY)
    engine = api.PhotoEngine(FakeEmbedder(), Guesser())
    app.dependency_overrides.update(overrides(connect, mailbox, counters))
    app.dependency_overrides[api.photo_engine] = lambda: engine
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client(wired, mailbox, db):
    browser = new_client()
    assert login(browser, mailbox, EMAIL).status_code == 200
    return browser


@pytest.fixture
def catalog(db) -> Catalog:
    return Catalog(db)


def publish(db, catalog, *, days_old=1.0, title="شنطة"):
    offer = catalog.offer(
        catalog.post(catalog.channel(), days_old=days_old), title=title
    )
    db.execute(
        "UPDATE offers SET category_id = "
        "(SELECT id FROM categories WHERE slug = 'beauty') WHERE id = %s",
        (offer,),
    )
    index_titles(db)
    return offer


def search(client, q="شنطة"):
    return client.get(f"/search/text?q={q}")


def me(client) -> dict:
    return client.get("/auth/me").json()["plan"]


def user_of(db) -> int:
    return db.execute("SELECT id FROM users WHERE email = %s", (EMAIL,)).fetchone()[0]


def spend(db, kind="name", *, week, month):
    seed_counter(db, user_of(db), quota.database_now(db), kind, week=week, month=month)


def counted_rows(db) -> list[bool]:
    return [r[0] for r in db.execute("SELECT counted FROM searches ORDER BY id")]


def test_a_search_that_shows_a_recent_offer_is_counted(client, db, catalog):
    publish(db, catalog)
    answer = search(client).json()
    assert answer["counted"] is True
    assert (answer["usage"]["week_left"], answer["usage"]["month_left"]) == (39, 99)
    assert me(client)["name"]["week_left"] == 39
    assert me(client)["photo"]["week_left"] == 20
    assert counted_rows(db) == [True]


def not_counted(client, db, answer):
    assert answer.json().get("counted", False) is False
    assert me(client)["name"]["week_left"] == 40
    assert me(client)["photo"]["week_left"] == 20
    assert True not in counted_rows(db)


def test_nothing_found_is_not_counted(client, db):
    not_counted(client, db, search(client, "tracteur"))


def test_old_offers_only_are_not_counted(client, db, catalog):
    publish(db, catalog, days_old=31)
    answer = search(client)
    assert answer.json()["offers_count"] == 1 and answer.json()["only_old"]
    not_counted(client, db, answer)


def test_hidden_similar_products_are_not_counted(client, db, catalog):
    publish(db, catalog)
    # A free account: the category listing of a photo search is not shown.
    db.execute("UPDATE users SET trial_eligible = false")
    answer = client.post("/search/photo", content=encoded(picture(1)))
    assert answer.json()["offers_count"] == 0
    not_counted(client, db, answer)


@pytest.mark.parametrize(
    "request_of",
    [
        lambda c: c.get("/search/text?q="),
        lambda c: c.get("/search/text?q=sac&days=3"),
        lambda c: c.post("/search/photo", content=b"not a picture"),
        lambda c: c.post("/search/photo", content=b""),
        lambda c: c.post(
            "/search/photo", content=b"x" * (images.MAX_FILE_BYTES + 1)
        ),
    ],
)
def test_refused_requests_are_not_counted(client, db, catalog, request_of):
    publish(db, catalog)
    answer = request_of(client)
    assert answer.status_code >= 400
    not_counted(client, db, answer)


def test_a_failing_search_is_not_counted(client, db, catalog, monkeypatch):
    publish(db, catalog)

    def broken(*args, **kwargs):
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(text, "text_results", broken)
    with pytest.raises(RuntimeError):
        search(client)
    assert db.execute("SELECT count(*) FROM usage_counters").fetchone()[0] == 0


@pytest.mark.parametrize(
    "week, month, code", [(40, 40, "quota_week"), (3, 100, "quota_month")]
)
def test_the_wall_says_when_searches_come_back(
    client, db, catalog, monkeypatch, week, month, code
):
    publish(db, catalog)
    spend(db, week=week, month=month)

    def never(*args, **kwargs):
        raise AssertionError("a refused search must cost nothing")

    monkeypatch.setattr(text, "text_results", never)
    answer = search(client)
    assert answer.status_code == 403
    detail = answer.json()["detail"]
    assert (detail["code"], detail["kind"], detail["plan"]) == (code, "name", "free")
    assert detail["usage"]["week_limit"] == 40
    assert detail["usage"]["week_resets_at"] and detail["usage"]["month_resets_at"]
    assert "groups" not in answer.json()


def test_the_photo_wall_comes_before_the_photo_is_read(client, db):
    spend(db, "photo", week=20, month=20)
    answer = client.post("/search/photo", content=b"never decoded")
    assert answer.json()["detail"]["code"] == "quota_week"


def test_twenty_searches_together_with_one_left(
    client, db, catalog, monkeypatch
):
    publish(db, catalog)
    spend(db, week=39, month=39)
    number = 20
    # All of them pass the first check before any of them is counted.
    barrier = threading.Barrier(number)
    real = text.text_results

    def slow(*args, **kwargs):
        found = real(*args, **kwargs)
        barrier.wait(timeout=60)
        return found

    monkeypatch.setattr(text, "text_results", slow)
    cookies = dict(client.cookies)

    def one(_):
        browser = new_client()
        browser.cookies.update(cookies)
        return search(browser)

    with ThreadPoolExecutor(number) as pool:
        answers = list(pool.map(one, range(number)))
    passed = [a for a in answers if a.status_code == 200]
    refused = [a for a in answers if a.status_code == 403]
    assert (len(passed), len(refused)) == (1, number - 1)
    assert passed[0].json()["counted"] and passed[0].json()["offers_count"] == 1
    assert all("groups" not in a.json() for a in refused)
    assert me(client)["name"]["week_left"] == 0
    assert counted_rows(db) == [True]


def test_without_accounts_nothing_is_counted(db, connect, catalog):
    publish(db, catalog)
    app.dependency_overrides.update(overrides(connect, Mailbox(), FakeLimiter()))
    try:
        answer = search(new_client()).json()
        assert (answer["counted"], answer["usage"]) == (False, None)
    finally:
        app.dependency_overrides.clear()


# --- Hidden limits ------------------------------------------------------------------


@pytest.mark.parametrize(
    "kind, window, most",
    [("photo", 60, 10), ("photo", 3600, 120), ("name", 60, 30), ("name", 3600, 300)],
)
@pytest.mark.parametrize("subject", ["user", "device"])
def test_the_limits_of_an_account_and_of_a_device(db, kind, window, most, subject):
    counters = FakeLimiter()
    who = {"user_id": 7} if subject == "user" else {"device_id": 7}
    counters.counts[(f"burst:{subject}:7:{kind}", window)] = most - 1
    burst.check(db, counters, ip="10.0.0.1", kind=kind, **who)
    with pytest.raises(burst.TooFast) as refused:
        burst.check(db, counters, ip="10.0.0.1", kind=kind, **who)
    assert refused.value.retry_after == window


@pytest.mark.parametrize("window, most", [(60, 60), (3600, 600)])
def test_the_limits_of_an_address(db, window, most):
    counters = FakeLimiter()
    counters.counts[("burst:ip:10.0.0.1:any", window)] = most - 1
    burst.check(db, counters, ip="10.0.0.1")
    with pytest.raises(burst.TooFast):
        burst.check(db, counters, ip="10.0.0.1")
    burst.check(db, counters, ip="10.0.0.2")


def test_too_fast_is_refused_and_not_counted(client, db, catalog, counters):
    publish(db, catalog)
    counters.counts.clear()
    codes = [search(client).status_code for _ in range(31)]
    assert codes == [200] * 30 + [429]
    assert search(client).json()["detail"] == {"code": "too_fast", "retry_after": 60}
    assert me(client)["name"]["week_left"] == 10
    assert len(counted_rows(db)) == 30


def test_a_third_refusal_in_a_day_is_logged_once(client, counters, caplog):
    counters.counts[("burst:ip:testclient:any", 60)] = 60
    with caplog.at_level(logging.WARNING, logger="lguitou.burst"):
        for _ in range(5):
            assert client.get("/today").status_code == 429
    assert [r.message for r in caplog.records if "ALERT" in r.message] == [
        "ALERT: ip:testclient refused 3 times in a day"
    ]


@pytest.mark.parametrize("path", ["/today", "/offers/1", "/search/text?q=sac"])
def test_a_forged_header_does_not_change_the_address(client, counters, path):
    counters.counts[("burst:ip:testclient:any", 60)] = 60
    answer = client.get(
        path, headers={"X-Forwarded-For": "10.9.9.9", "X-Real-IP": "10.8.8.8"}
    )
    assert answer.status_code == 429


@pytest.mark.parametrize("path", ["/auth/otp/request", "/auth/otp/verify"])
def test_login_endpoints_have_the_address_limit(wired, counters, path):
    counters.counts[("burst:ip:testclient:any", 60)] = 60
    answer = new_client().post(path, json={"email": EMAIL, "code": "123456"})
    assert answer.status_code == 429


def test_without_redis_searches_go_on_and_the_plan_limit_stays(
    client, db, catalog, counters, caplog
):
    publish(db, catalog)
    counters.down = True
    spend(db, week=39, month=39)
    with caplog.at_level(logging.WARNING, logger="lguitou.burst"):
        assert search(client).status_code == 200
    assert "Redis does not answer" in caplog.text
    assert search(client).json()["detail"]["code"] == "quota_week"
    # Asking for a code stays closed.
    asked = client.post(
        "/auth/otp/request", json={"email": EMAIL}, headers={"Origin": ORIGIN}
    )
    assert asked.status_code == 503
