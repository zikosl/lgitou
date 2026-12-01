"""/today and the report button, on the test database. SYNTHETIC."""

from datetime import datetime, timezone

import pytest

pytest.importorskip("PIL")
pytest.importorskip("imagehash")

from fastapi.testclient import TestClient  # noqa: E402
from search_helpers import Catalog  # noqa: E402

from lguitou_api import reports  # noqa: E402
from lguitou_api.main import app  # noqa: E402
from lguitou_api.search import api, today  # noqa: E402

# 10:00 in Algiers (UTC+1).
NOON = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


@pytest.fixture
def client(db, connect):
    def connection():
        yield connect()

    app.dependency_overrides[api.connection] = connection
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def catalog(db) -> Catalog:
    return Catalog(db)


def at(db, catalog, when: str, *, channel=None, product=None, price=None,
       wilaya=None, category=None, status="active"):
    """One offer published at this UTC time."""
    channel = channel or catalog.channel()
    post = catalog.post(channel)
    db.execute("UPDATE raw_posts SET posted_at = %s WHERE id = %s", (when, post))
    offer = catalog.offer(post, title="منتج", status=status)
    db.execute(
        "UPDATE offers SET product_id = %s, price_dzd = %s::numeric, "
        "price_unit = CASE WHEN %s::numeric IS NULL THEN NULL ELSE 'piece' END, "
        "wilaya_code = %s, category_id = (SELECT id FROM categories WHERE slug = %s) "
        "WHERE id = %s",
        (product, price, price, wilaya, category, offer),
    )
    return offer


def product(db) -> int:
    return db.execute("INSERT INTO products DEFAULT VALUES RETURNING id").fetchone()[0]


def ids(feed):
    return [[offer.id for offer in group.offers] for group in feed.groups]


def test_the_day_starts_at_midnight_in_algiers(db, catalog):
    # 23:30 UTC on 30 November is 00:30 on 1 December in Algiers.
    after = at(db, catalog, "2026-11-30 23:30+00")
    at(db, catalog, "2026-11-30 22:59+00")
    feed = today.today_feed(db, as_of=NOON)
    assert str(feed.day) == "2026-12-01" and feed.is_today
    assert ids(feed) == [[after]]


def test_an_empty_day_shows_the_latest_one_and_says_so(db, catalog):
    old = at(db, catalog, "2026-11-28 10:00+00")
    at(db, catalog, "2026-11-27 10:00+00")
    feed = today.today_feed(db, as_of=NOON)
    assert str(feed.day) == "2026-11-28" and not feed.is_today
    assert ids(feed) == [[old]]


def test_nothing_older_than_a_week_replaces_today(db, catalog):
    at(db, catalog, "2026-11-24 10:00+00")
    feed = today.today_feed(db, as_of=NOON)
    assert feed.day is None and feed.groups == () and feed.next_offset is None


def test_a_later_publication_is_not_shown_yet(db, catalog):
    at(db, catalog, "2026-12-01 12:00+00")
    assert today.today_feed(db, as_of=NOON).day is None


def test_hidden_offers_and_channels_stay_out(db, catalog):
    at(db, catalog, "2026-12-01 08:00+00", status="hidden")
    at(db, catalog, "2026-12-01 08:00+00", channel=catalog.channel(status="pending"))
    assert today.today_feed(db, as_of=NOON).day is None


def test_one_product_is_one_group_cheapest_first(db, catalog):
    same = product(db)
    dear = at(db, catalog, "2026-12-01 06:00+00", product=same, price=900)
    cheap = at(db, catalog, "2026-12-01 05:00+00", product=same, price=700)
    alone = at(db, catalog, "2026-12-01 07:00+00")
    feed = today.today_feed(db, as_of=NOON)
    # The newest publication first.
    assert ids(feed) == [[alone], [cheap, dear]]
    assert feed.groups[1].sellers == 2
    assert (feed.total_groups, feed.total_offers) == (2, 3)


def test_pages_follow_each_other(db, catalog):
    made = [at(db, catalog, f"2026-12-01 0{hour}:00+00") for hour in range(1, 6)]
    first = today.today_feed(db, limit=2, as_of=NOON)
    second = today.today_feed(db, limit=2, offset=first.next_offset, as_of=NOON)
    last = today.today_feed(db, limit=2, offset=second.next_offset, as_of=NOON)
    assert ids(first) + ids(second) + ids(last) == [[o] for o in reversed(made)]
    assert last.next_offset is None
    beyond = today.today_feed(db, offset=50, as_of=NOON)
    assert beyond.groups == () and beyond.next_offset is None


def test_filters_by_wilaya_and_category(db, catalog):
    kept = at(db, catalog, "2026-12-01 06:00+00", wilaya=12, category="beauty")
    at(db, catalog, "2026-12-01 07:00+00", wilaya=16, category="beauty")
    at(db, catalog, "2026-12-01 08:00+00", wilaya=12, category="kids")
    feed = today.today_feed(db, wilaya=12, category="beauty", as_of=NOON)
    assert ids(feed) == [[kept]]


def test_the_endpoint_gives_the_contact_of_every_offer(client, db, catalog):
    offer = catalog.offer(catalog.post(catalog.channel(), days_old=0.0001), title="x")
    db.execute(
        "UPDATE offers SET contact_phone = '+213550000000' WHERE id = %s", (offer,)
    )
    answer = client.get("/today").json()
    # Just after midnight in Algiers the post may belong to the day before.
    assert answer["day"] and answer["total_offers"] == 1
    shown = answer["groups"][0]["offers"][0]
    assert shown["id"] == offer
    assert shown["contact_phones"] == ["+213550000000"]


def test_the_endpoint_on_an_empty_catalog(client):
    assert client.get("/today").json() == {
        "day": None, "is_today": False, "total_groups": 0, "total_offers": 0,
        "groups": [], "next_offset": None, "limited": False, "cheapest_first": True,
    }


@pytest.mark.parametrize(
    "query", ["category=cars", "limit=0", "limit=51", "offset=-1", "wilaya=0"]
)
def test_bad_filters_are_refused(client, query):
    assert client.get(f"/today?{query}").status_code in (400, 422)


# --- Reports -------------------------------------------------------------------


def shown_offer(catalog, **options):
    return catalog.offer(catalog.post(catalog.channel(), **options), title="x")


def test_a_report_is_kept_with_the_post_it_points_to(client, db, catalog):
    offer = shown_offer(catalog)
    answer = client.post(
        f"/offers/{offer}/report",
        json={"reason": "scam", "note": "  طلب عربون\x00\x1b[2J "},
    )
    assert answer.status_code == 201 and answer.json() == {"received": True}
    (found,) = reports.open_reports(db)
    assert (found.offer_id, found.reason) == (offer, "scam")
    assert found.post_url.startswith("https://t.me/canal_test_1/")
    assert "\x00" not in found.note and "\x1b" not in found.note
    # Nothing is hidden before a person has read it.
    assert client.get(f"/offers/{offer}").status_code == 200


def test_a_report_without_note(client, db, catalog):
    offer = shown_offer(catalog)
    answer = client.post(f"/offers/{offer}/report", json={"reason": "sold_out"})
    assert answer.status_code == 201
    assert reports.open_reports(db)[0].note is None


@pytest.mark.parametrize(
    "body",
    [{}, {"reason": "boring"}, {"reason": "other", "note": "x" * 501}],
)
def test_a_bad_report_is_refused(client, db, catalog, body):
    offer = shown_offer(catalog)
    assert client.post(f"/offers/{offer}/report", json=body).status_code == 422
    assert reports.open_reports(db) == []


@pytest.mark.parametrize("offer", [0, 987654321, 2**64])
def test_an_unknown_offer_cannot_be_reported(client, offer):
    answer = client.post(f"/offers/{offer}/report", json={"reason": "other"})
    assert answer.status_code == 404


def test_an_offer_that_is_no_longer_shown_cannot_be_reported(client, db, catalog):
    offer = shown_offer(catalog, days_old=61)
    answer = client.post(f"/offers/{offer}/report", json={"reason": "other"})
    assert answer.status_code == 404


@pytest.mark.parametrize(
    "kind", ["text/plain", "application/x-www-form-urlencoded", None]
)
def test_only_json_is_accepted(client, db, catalog, kind):
    offer = shown_offer(catalog)
    headers = {"Content-Type": kind} if kind else {}
    answer = client.post(
        f"/offers/{offer}/report", content=b'{"reason": "other"}', headers=headers
    )
    assert answer.status_code == 415
    assert reports.open_reports(db) == []


def test_one_offer_cannot_collect_endless_reports(client, catalog, monkeypatch):
    monkeypatch.setattr(reports, "MAX_OPEN_PER_OFFER", 2)
    offer, other = shown_offer(catalog), shown_offer(catalog)
    send = lambda target: client.post(  # noqa: E731
        f"/offers/{target}/report", json={"reason": "price"}
    ).status_code
    assert [send(offer), send(offer), send(offer), send(other)] == [201, 201, 429, 201]


def test_reports_are_limited_per_hour(client, db, catalog, monkeypatch):
    monkeypatch.setattr(reports, "MAX_PER_HOUR", 2)
    codes = [
        client.post(
            f"/offers/{shown_offer(catalog)}/report", json={"reason": "price"}
        ).status_code
        for _ in range(3)
    ]
    assert codes == [201, 201, 429]
    db.execute("UPDATE reports SET created_at = now() - interval '2 hours'")
    later = client.post(
        f"/offers/{shown_offer(catalog)}/report", json={"reason": "price"}
    )
    assert later.status_code == 201


def test_a_report_outlives_its_offer(client, db, catalog):
    offer = shown_offer(catalog)
    client.post(f"/offers/{offer}/report", json={"reason": "removal"})
    db.execute("DELETE FROM offers WHERE id = %s", (offer,))
    (found,) = reports.open_reports(db)
    assert found.offer_id is None and found.post_url


def test_the_command_lists_and_closes(db, catalog, client, test_database, capsys,
                                      monkeypatch):
    offer = shown_offer(catalog)
    client.post(f"/offers/{offer}/report", json={"reason": "price", "note": "a\nb"})
    monkeypatch.setattr(reports, "database_url", lambda: test_database)
    assert reports.main([]) == 0
    listed = capsys.readouterr().out
    assert "price" in listed and "a b" in listed and "1 open" in listed
    number = str(reports.open_reports(db)[0].id)
    assert reports.main(["--handled", number]) == 0
    assert "1 handled" in capsys.readouterr().out
    assert reports.open_reports(db) == []
    # Closing twice changes nothing.
    assert reports.close_reports(db, [int(number)], "dismissed") == 0
