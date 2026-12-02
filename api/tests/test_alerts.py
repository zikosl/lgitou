"""Arrival alerts by Telegram bot (task 22). SYNTHETIC, fake Telegram."""

import pytest
from search_helpers_text import TextShop

from lguitou_api.accounts import alerts
from lguitou_api.search.textindex import index_titles

BASE = "https://example.test"


def make_user(db, email="a@b.test") -> int:
    return db.execute(
        "INSERT INTO users (email) VALUES (%s) RETURNING id", (email,)
    ).fetchone()[0]


def link(db, user: int, chat: int = 111) -> None:
    token = alerts.start_link(db, user, consent=True, version="v1")
    assert alerts.confirm_start(db, token, chat_id=chat, private=True)


class Telegram:
    def __init__(self):
        self.sent: list[tuple[int, str]] = []
        self.fail: Exception | None = None

    def __call__(self, chat_id: int, text: str) -> None:
        if self.fail:
            raise self.fail
        self.sent.append((chat_id, text))


def arrive(db, shop: TextShop, title: str, **kw) -> int:
    offer = shop.add(title, **kw)
    index_titles(db)
    return offer


def test_cap_and_ownership(db):
    user, other = make_user(db), make_user(db, "c@d.test")
    first = alerts.create(db, user, "  sac   dos ", most=2)
    alerts.create(db, user, "montre", most=2)
    with pytest.raises(alerts.AlertLimit) as limit:
        alerts.create(db, user, "tablier", most=2)
    assert limit.value.most == 2
    assert [a.query for a in alerts.listed(db, user)] == ["montre", "sac dos"]
    assert not alerts.remove(db, other, first)
    assert alerts.remove(db, user, first)


def test_consent_is_required_and_stored(db):
    user = make_user(db)
    with pytest.raises(alerts.ConsentMissing):
        alerts.start_link(db, user, consent=False, version="v1")
    assert alerts.link_state(db, user) == "none"
    alerts.start_link(db, user, consent=True, version="v1")
    assert alerts.link_state(db, user) == "pending"
    row = db.execute(
        "SELECT consent_at, consent_version, chat_id FROM telegram_links"
    ).fetchone()
    assert row[0] is not None and row[1] == "v1" and row[2] is None


def test_token_is_single_use_private_only_and_hashed(db):
    user = make_user(db)
    token = alerts.start_link(db, user, consent=True, version="v1")
    stored = db.execute("SELECT token_hash FROM telegram_link_tokens").fetchone()[0]
    assert token not in stored and len(stored) == 64
    assert not alerts.confirm_start(db, token, chat_id=5, private=False)
    assert alerts.confirm_start(db, token, chat_id=5, private=True)
    assert alerts.link_state(db, user) == "active"
    assert not alerts.confirm_start(db, token, chat_id=6, private=True)


def test_token_expires(db):
    user = make_user(db)
    token = alerts.start_link(db, user, consent=True, version="v1")
    db.execute("UPDATE telegram_link_tokens SET expires_at = now() - interval '1 s'")
    assert not alerts.confirm_start(db, token, chat_id=5, private=True)
    assert alerts.link_state(db, user) == "pending"


def test_unlink_erases_chat_id_and_account_deletion_erases_everything(db):
    user = make_user(db)
    link(db, user, chat=42)
    assert alerts.unlink(db, chat_id=42)
    assert alerts.link_state(db, user) == "none"
    link(db, user, chat=43)
    alerts.create(db, user, "sac", most=3)
    db.execute("DELETE FROM users WHERE id = %s", (user,))
    for table in ("telegram_links", "telegram_link_tokens", "alerts"):
        assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0


def test_scan_only_new_offers_after_the_alert_and_only_linked_users(db):
    shop = TextShop(db)
    linked, unlinked = make_user(db), make_user(db, "c@d.test")
    link(db, linked)
    old = arrive(db, shop, "حقيبة ظهر مدرسية")
    db.execute("UPDATE offers SET created_at = now() - interval '1 hour'")
    alerts.create(db, linked, "حقيبة ظهر", most=3)
    alerts.create(db, unlinked, "حقيبة ظهر", most=3)
    assert alerts.scan(db) == 0
    new = arrive(db, shop, "حقيبة ظهر جديدة")
    assert alerts.scan(db) == 1
    assert alerts.scan(db) == 0  # once per alert and offer
    got = db.execute("SELECT offer_id FROM alert_events").fetchall()
    assert got == [(new,)] and old != new


def test_deliver_sends_one_message_without_contact_and_with_stop(db):
    shop = TextShop(db)
    user = make_user(db)
    link(db, user, chat=77)
    alerts.create(db, user, "حقيبة ظهر", most=3)
    arrive(db, shop, "حقيبة ظهر مدرسية", price=1200, wilaya=12)
    db.execute(
        "UPDATE offers SET contact_phone = '0550000000', contact_handle = '@seller'"
    )
    alerts.scan(db)
    telegram = Telegram()
    assert alerts.deliver(db, telegram, base_url=BASE) == 1
    (chat, text), = telegram.sent
    assert chat == 77
    assert "1200" in text and "/stop" in text and BASE in text
    assert "0550000000" not in text and "@seller" not in text
    assert alerts.deliver(db, telegram, base_url=BASE) == 0


def test_blocked_bot_erases_the_link_and_rate_limit_keeps_the_rows(db):
    shop = TextShop(db)
    user = make_user(db)
    link(db, user, chat=88)
    alerts.create(db, user, "حقيبة ظهر", most=3)
    arrive(db, shop, "حقيبة ظهر مدرسية")
    alerts.scan(db)
    telegram = Telegram()
    telegram.fail = alerts.RateLimited()
    assert alerts.deliver(db, telegram, base_url=BASE) == 0
    assert db.execute("SELECT count(*) FROM alert_events WHERE sent_at IS NULL").fetchone()[0] == 1
    telegram.fail = alerts.Blocked()
    assert alerts.deliver(db, telegram, base_url=BASE) == 0
    assert alerts.link_state(db, user) == "none"


def test_daily_cap_of_messages(db, monkeypatch):
    shop = TextShop(db)
    user = make_user(db)
    link(db, user)
    alerts.create(db, user, "حقيبة ظهر", most=3)
    monkeypatch.setattr(alerts, "DAILY_MESSAGES", 2)
    telegram = Telegram()
    for number in range(3):
        arrive(db, shop, f"حقيبة ظهر نموذج {number}")
        alerts.scan(db)
        alerts.deliver(db, telegram, base_url=BASE)
        db.execute("UPDATE alert_events SET sent_at = sent_at - interval '1 s' "
                   "WHERE sent_at IS NOT NULL")
    assert len(telegram.sent) == 2
