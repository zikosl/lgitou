"""Saved offers and the offer made at a limit (0009 P6). SYNTHETIC."""

import threading
from concurrent.futures import ThreadPoolExecutor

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
from search_helpers import Catalog  # noqa: E402

from lguitou_api.accounts import admin, billing, saved  # noqa: E402
from lguitou_api.main import app  # noqa: E402

PHONE = "+213550000000"


@pytest.fixture
def mailbox():
    return Mailbox()


@pytest.fixture
def wired(monkeypatch, db, connect, mailbox):
    monkeypatch.setenv("ACCOUNTS", "on")
    monkeypatch.setenv("AUTH_HMAC_KEY", KEY)
    monkeypatch.delenv("WHATSAPP_NUMBER", raising=False)
    app.dependency_overrides.update(overrides(connect, mailbox, FakeLimiter()))
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client(wired, mailbox):
    browser = new_client()
    assert login(browser, mailbox).status_code == 200
    return browser


@pytest.fixture
def catalog(db) -> Catalog:
    return Catalog(db)


def publish(db, catalog, *, channel=None, title="شنطة", post=None, item=0):
    post = post or catalog.post(channel or catalog.channel())
    offer = db.execute(
        "INSERT INTO offers (raw_post_id, channel_id, item_no, title, posted_at, "
        "price_dzd, price_unit, contact_phone) SELECT id, channel_id, %s, %s, "
        "posted_at, 900, 'piece', %s FROM raw_posts WHERE id = %s RETURNING id",
        (item, title, PHONE, post),
    ).fetchone()[0]
    return offer


def user(db) -> int:
    return db.execute("SELECT id FROM users").fetchone()[0]


def save(client, offer):
    return client.post("/saved", json={"offer_id": offer})


def items(client) -> list:
    return client.get("/saved").json()["items"]


def test_a_saved_offer_is_shown_live_with_its_contact(client, db, catalog):
    offer = publish(db, catalog)
    assert save(client, offer).status_code == 201
    (item,) = items(client)
    assert item["offer"]["id"] == offer
    assert item["offer"]["contact_phones"] == [PHONE]
    assert client.get("/saved").json()["max"] == 10
    db.execute("UPDATE offers SET price_dzd = 750")
    assert items(client)[0]["offer"]["price_dzd"] == 750


def test_nothing_of_the_contact_or_price_is_copied(client, db, catalog):
    offer = publish(db, catalog, title="شنطة 0550 00 00 00 و +213-660-11-22-33 مقاس 42")
    save(client, offer)
    columns = [
        row[0]
        for row in db.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = 'saved_offers'"
        )
    ]
    assert not [c for c in columns if "phone" in c or "price" in c or "image" in c]
    title = db.execute("SELECT title FROM saved_offers").fetchone()[0]
    assert title == "شنطة و مقاس 42"


def test_saving_twice_keeps_one(client, db, catalog):
    offer = publish(db, catalog)
    first, second = save(client, offer).json(), save(client, offer).json()
    assert first == second and len(items(client)) == 1


def test_free_keeps_ten_and_a_bigger_plan_more(client, db, catalog):
    offers = [publish(db, catalog) for _ in range(12)]
    codes = [save(client, offer).status_code for offer in offers[:11]]
    assert codes == [201] * 10 + [403]
    refused = save(client, offers[10]).json()["detail"]
    assert refused == {"code": "saved_limit", "max": 10}
    # Already saved: not an addition.
    assert save(client, offers[0]).status_code == 201
    admin.grant(db, user(db), "debutant", 30)
    assert save(client, offers[10]).status_code == 201
    # Back to free: everything stays, adding is stopped.
    db.execute("UPDATE subscriptions SET cancelled_at = now()")
    assert len(items(client)) == 11
    assert save(client, offers[11]).status_code == 403
    for item in items(client)[:2]:
        assert client.delete(f"/saved/{item['id']}").status_code == 204
    assert save(client, offers[11]).status_code == 201


def test_saves_sent_together_stop_at_the_limit(client, db, connect, catalog):
    offers = [publish(db, catalog) for _ in range(8)]
    channel = {
        o: db.execute("SELECT channel_id FROM offers WHERE id = %s", (o,)).fetchone()[0]
        for o in offers
    }
    owner = user(db)
    connections = [connect() for _ in offers]
    barrier = threading.Barrier(len(offers))

    def one(pair):
        conn, offer = pair
        barrier.wait(timeout=30)
        try:
            saved.save(conn, owner, offer_id=offer, channel_id=channel[offer],
                       title="x", post_url="https://t.me/x/1", most=3)
        except saved.SavedLimit:
            return False
        return True

    with ThreadPoolExecutor(len(offers)) as pool:
        assert sum(pool.map(one, zip(connections, offers))) == 3


def test_a_deleted_offer_leaves_its_title_and_link(client, db, catalog):
    offer = publish(db, catalog)
    save(client, offer)
    db.execute("DELETE FROM raw_posts")
    (item,) = items(client)
    assert item["offer"] is None and item["title"] == "شنطة"
    assert item["post_url"].startswith("https://t.me/canal_test_1/")


def test_an_offer_read_again_is_found_when_the_post_has_one(client, db, catalog):
    post = catalog.post(catalog.channel())
    offer = publish(db, catalog, post=post)
    save(client, offer)
    db.execute("DELETE FROM offers")
    again = publish(db, catalog, post=post)
    assert items(client)[0]["offer"]["id"] == again


def test_an_offer_read_again_among_several_stays_unknown(client, db, catalog):
    post = catalog.post(catalog.channel())
    offer = publish(db, catalog, post=post)
    save(client, offer)
    db.execute("DELETE FROM offers")
    publish(db, catalog, post=post)
    publish(db, catalog, post=post, item=1)
    assert items(client)[0]["offer"] is None


def test_a_removed_channel_leaves_nothing(client, db, catalog):
    channel = catalog.channel()
    save(client, publish(db, catalog, channel=channel))
    save(client, publish(db, catalog))
    db.execute("UPDATE channels SET status = 'paused' WHERE id = %s", (channel,))
    assert len(items(client)) == 2
    db.execute("UPDATE channels SET status = 'removed' WHERE id = %s", (channel,))
    assert len(items(client)) == 1
    assert db.execute("SELECT count(*) FROM saved_offers").fetchone()[0] == 1


def test_one_account_never_touches_another(client, db, catalog, mailbox, wired):
    offer = publish(db, catalog)
    number = save(client, offer).json()["id"]
    other = new_client()
    login(other, mailbox, "other@example.test")
    assert items(other) == []
    assert other.delete(f"/saved/{number}").status_code == 404
    assert len(items(client)) == 1


def test_deleting_the_account_deletes_the_saved_offers(client, db, catalog):
    save(client, publish(db, catalog))
    client.post("/auth/account/delete", json={"confirm": "delete"})
    assert db.execute("SELECT count(*) FROM saved_offers").fetchone()[0] == 0


@pytest.mark.parametrize("offer", [999999, 0, -1, 2**64])
def test_an_unknown_offer_cannot_be_saved(client, offer):
    assert save(client, offer).status_code in (404, 422)


def test_saving_needs_a_session_and_our_origin(wired):
    visitor = new_client()
    assert visitor.get("/saved").status_code == 401
    assert save(visitor, 1).status_code == 401
    assert visitor.delete("/saved/1").status_code == 401
    stranger = new_client("https://evil.test")
    assert stranger.delete("/saved/1").json()["detail"]["code"] == "bad_origin"


def test_without_accounts_there_is_no_list(db, connect):
    app.dependency_overrides.update(overrides(connect, Mailbox(), FakeLimiter()))
    try:
        answer = new_client().get("/saved")
        assert answer.json()["detail"]["code"] == "accounts_off"
    finally:
        app.dependency_overrides.clear()


# --- The offer made at a limit ---------------------------------------------------


def upgrade(client) -> dict:
    return client.get("/auth/upgrade").json()


def test_a_free_account_is_offered_the_first_paid_plan(client):
    assert upgrade(client) == {
        "current": "free",
        "next": {
            "code": "debutant", "photo_week": 150, "photo_month": 400,
            "name_week": 500, "name_month": 1200,
            "prices": {"30": 990, "90": 2590},
        },
        # A first payment starts on 30 days, and no number: no button.
        "preselected": 30,
        "whatsapp": None,
    }


@pytest.mark.parametrize(
    "plan, following", [("debutant", "pro"), ("pro", "business"), ("business", None)]
)
def test_each_plan_is_offered_the_next(client, db, plan, following):
    admin.grant(db, user(db), plan, 30)
    found = upgrade(client)
    assert found["current"] == plan
    assert (found["next"] and found["next"]["code"]) == following
    # A plan given for free is not a payment.
    assert found["preselected"] == 30


def test_a_renewal_starts_on_ninety_days(client, db):
    db.execute(
        "WITH s AS (INSERT INTO subscriptions (owner_user_id, plan_code, "
        "entitlements_id, accounts, source, price_id, duration_days, ends_at) "
        "SELECT %s, 'debutant', e.id, e.accounts, 'paid', p.id, 30, now() "
        "FROM plan_entitlements e JOIN plan_prices p ON p.plan_code = e.plan_code "
        "AND p.duration_days = 30 WHERE e.plan_code = 'debutant' RETURNING id) "
        "INSERT INTO subscription_members (subscription_id, seat_no, accounts, "
        "user_id) SELECT id, 1, 1, %s FROM s",
        (user(db), user(db)),
    )
    assert upgrade(client)["preselected"] == 90


@pytest.mark.parametrize(
    "raw, number",
    [
        ("+213 550 00 00 00", "213550000000"),
        ("213550000000", "213550000000"),
        ("", None),
        ("0550000000", None),
        ("wa.me/213550000000", None),
        ("213550000000?text=x", None),
    ],
)
def test_the_whatsapp_number(monkeypatch, raw, number):
    monkeypatch.setenv("WHATSAPP_NUMBER", raw)
    assert billing.whatsapp_number() == number
