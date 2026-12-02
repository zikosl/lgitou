"""Alert endpoints and the Telegram bot handler (task 22). SYNTHETIC, fake Telegram."""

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

from lguitou_api import telegram_bot  # noqa: E402
from lguitou_api.accounts import admin, alerts  # noqa: E402
from lguitou_api.main import app  # noqa: E402


@pytest.fixture
def mailbox():
    return Mailbox()


@pytest.fixture
def client(monkeypatch, db, connect, mailbox):
    monkeypatch.setenv("ACCOUNTS", "on")
    monkeypatch.setenv("AUTH_HMAC_KEY", KEY)
    monkeypatch.setenv("TELEGRAM_BOT_USERNAME", "@lguitou_test_bot")
    app.dependency_overrides.update(overrides(connect, mailbox, FakeLimiter()))
    browser = new_client()
    assert login(browser, mailbox).status_code == 200
    yield browser
    app.dependency_overrides.clear()


def user(db) -> int:
    return db.execute("SELECT id FROM users").fetchone()[0]


def test_alert_cap_follows_the_plan(client, db):
    # Free: 1 alert.
    assert client.post("/alerts", json={"query": "حقيبة"}).status_code == 201
    refused = client.post("/alerts", json={"query": "ساعة"})
    assert refused.status_code == 403
    assert refused.json()["detail"] == {"code": "alert_limit", "max": 1}
    admin.grant(db, user(db), "debutant", 30)
    assert client.post("/alerts", json={"query": "ساعة"}).status_code == 201
    listed = client.get("/alerts").json()
    assert listed["max"] == 3 and listed["telegram"] == "none"
    assert len(listed["items"]) == 2


def test_alerts_are_private_and_deletable(client, db):
    number = client.post("/alerts", json={"query": "حقيبة"}).json()["id"]
    other = new_client()
    mailbox = Mailbox()
    app.dependency_overrides.update(overrides(lambda: db, mailbox, FakeLimiter()))
    assert client.delete(f"/alerts/{number}").status_code == 204
    assert client.delete(f"/alerts/{number}").status_code == 404
    assert other.get("/alerts").status_code in (401, 403)


def test_link_needs_consent_then_bot_confirms_and_stop_erases(client, db):
    refused = client.post("/telegram/link", json={"consent": False})
    assert refused.status_code == 422
    assert db.execute("SELECT count(*) FROM telegram_links").fetchone()[0] == 0
    url = client.post("/telegram/link", json={"consent": True}).json()["url"]
    assert url.startswith("https://t.me/lguitou_test_bot?start=")
    token = url.split("start=")[1]
    sent = []
    post = lambda method, payload: sent.append((method, payload)) or {}  # noqa: E731
    update = {"message": {"chat": {"id": 9, "type": "private"}, "text": f"/start {token}"}}
    telegram_bot.handle_update(db, update, post)
    assert client.get("/alerts").json()["telegram"] == "active"
    assert sent[-1][1]["text"] == telegram_bot.WELCOME
    telegram_bot.handle_update(
        db, {"message": {"chat": {"id": 9, "type": "private"}, "text": "/stop"}}, post
    )
    assert client.get("/alerts").json()["telegram"] == "none"
    assert db.execute("SELECT count(*) FROM telegram_links").fetchone()[0] == 0


def test_group_chat_and_bad_token_do_not_link(client, db):
    token = client.post("/telegram/link", json={"consent": True}).json()["url"].split("=")[1]
    sent = []
    post = lambda method, payload: sent.append(payload) or {}  # noqa: E731
    group = {"message": {"chat": {"id": -5, "type": "group"}, "text": f"/start {token}"}}
    wrong = {"message": {"chat": {"id": 9, "type": "private"}, "text": "/start nope"}}
    telegram_bot.handle_update(db, group, post)
    telegram_bot.handle_update(db, wrong, post)
    assert [m["text"] for m in sent] == [telegram_bot.BAD_LINK] * 2
    assert client.get("/alerts").json()["telegram"] == "pending"


def test_sender_maps_403_and_429():
    def failing(status):
        def post(method, payload):
            raise telegram_bot.HttpFailure(status)

        return telegram_bot.sender(post)

    with pytest.raises(alerts.Blocked):
        failing(403)(1, "x")
    with pytest.raises(alerts.RateLimited):
        failing(429)(1, "x")
    with pytest.raises(telegram_bot.HttpFailure):
        failing(500)(1, "x")


def test_link_without_a_configured_bot(client, monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_USERNAME")
    assert client.post("/telegram/link", json={"consent": True}).status_code == 503
