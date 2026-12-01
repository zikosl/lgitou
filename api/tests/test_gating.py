"""What each plan is shown (0009 P5; contacts never hidden, 0001). SYNTHETIC."""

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
from search_helpers import Catalog, FakeEmbedder, encoded, picture  # noqa: E402

from lguitou_api.accounts import admin  # noqa: E402
from lguitou_api.main import app  # noqa: E402
from lguitou_api.search import api, results  # noqa: E402
from lguitou_api.search.nearest import ImageHit  # noqa: E402
from lguitou_api.search.textindex import index_titles  # noqa: E402

EMAIL = "seller@example.test"
PHONE = "+213550000000"


class Guesser:
    def guess(self, vector):
        return "beauty"


@pytest.fixture
def mailbox():
    return Mailbox()


@pytest.fixture
def wired(monkeypatch, db, connect, mailbox):
    monkeypatch.setenv("ACCOUNTS", "on")
    monkeypatch.setenv("AUTH_HMAC_KEY", KEY)
    engine = api.PhotoEngine(FakeEmbedder(), Guesser())
    app.dependency_overrides.update(overrides(connect, mailbox, FakeLimiter()))
    app.dependency_overrides[api.photo_engine] = lambda: engine
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def seller(wired, db, mailbox):
    """A signed in browser on the given plan: free, trial, debutant, pro, business."""

    def make(plan: str):
        client = new_client()
        assert login(client, mailbox, EMAIL).status_code == 200
        if plan != "trial":
            db.execute("UPDATE users SET trial_eligible = false")
        if plan not in ("free", "trial"):
            user = db.execute("SELECT id FROM users").fetchone()[0]
            admin.grant(db, user, plan, 30)
        return client

    return make


@pytest.fixture
def catalog(db) -> Catalog:
    return Catalog(db)


def product(db) -> int:
    return db.execute("INSERT INTO products DEFAULT VALUES RETURNING id").fetchone()[0]


def publish(db, catalog, *, title="شنطة", product_id=None, price=1000, days_old=1.0):
    """One offer of one more wholesaler, with a phone."""
    offer = catalog.offer(
        catalog.post(catalog.channel(), days_old=days_old), title=title
    )
    db.execute(
        "UPDATE offers SET product_id = %s, price_dzd = %s::numeric, "
        "price_unit = 'piece', contact_phone = %s, "
        "category_id = (SELECT id FROM categories WHERE slug = 'beauty') "
        "WHERE id = %s",
        (product_id, price, PHONE, offer),
    )
    index_titles(db)
    return offer


def five_of_one_product(db, catalog) -> list[int]:
    """Oldest to newest, the newest the most expensive."""
    same = product(db)
    return [
        publish(db, catalog, product_id=same, price=100 * n, days_old=6 - n)
        for n in range(1, 6)
    ]


def shown(answer: dict) -> list[int]:
    return [offer["id"] for group in answer["groups"] for offer in group["offers"]]


def contacts(offers) -> list:
    return [offer["contact_phones"] for offer in offers]


# --- Search by name ---------------------------------------------------------------


def test_a_free_search_shows_the_three_newest_not_the_cheapest(seller, db, catalog):
    made = five_of_one_product(db, catalog)
    answer = seller("free").get("/search/text?q=شنطة").json()
    assert shown(answer) == made[::-1][:3]
    assert answer["offers_count"] == 3 and answer["more_offers"] == 2
    assert answer["cheapest_first"] is False
    offers = answer["groups"][0]["offers"]
    assert contacts(offers) == [[PHONE]] * 3
    assert all(offer["post_url"].startswith("https://t.me/") for offer in offers)
    # Nothing of the offers left out is in the answer.
    for hidden in made[:2]:
        assert f'"id": {hidden},' not in str(answer)


@pytest.mark.parametrize("plan", ["trial", "debutant", "pro", "business"])
def test_other_plans_see_everything_cheapest_first(seller, db, catalog, plan):
    made = five_of_one_product(db, catalog)
    answer = seller(plan).get("/search/text?q=شنطة").json()
    assert shown(answer) == made
    assert (answer["more_offers"], answer["cheapest_first"]) == (0, True)
    assert contacts(answer["groups"][0]["offers"]) == [[PHONE]] * 5


def test_nothing_left_out_means_no_more(seller, db, catalog):
    publish(db, catalog)
    assert seller("free").get("/search/text?q=شنطة").json()["more_offers"] == 0


def test_the_limit_counts_over_all_products(seller, db, catalog):
    for _ in range(4):
        publish(db, catalog, product_id=product(db))
    answer = seller("free").get("/search/text?q=شنطة").json()
    assert len(shown(answer)) == 3 and answer["more_offers"] == 1


def test_a_name_search_is_not_gated_by_tier(seller, db, catalog):
    # One word of the two: a similar product (tier 3), shown to everyone.
    publish(db, catalog, title="chargeur rapide")
    answer = seller("free").get("/search/text?q=chargeur+samsung").json()
    assert answer["offers_count"] == 1 and answer["best_tier"] > 1


def test_the_search_is_logged_with_the_user(seller, db, catalog):
    publish(db, catalog)
    seller("free").get("/search/text?q=شنطة")
    row = db.execute(
        "SELECT user_id, device_id, results_count FROM searches"
    ).fetchone()
    assert row[0] and row[1] and row[2] == 1


# --- Search by photo ----------------------------------------------------------------


def photo_page(db, catalog, plan_similar: bool, similarities, as_of=None):
    """photo_results for offers hit with these similarities."""
    hits = []
    for similarity in similarities:
        offer = publish(db, catalog, product_id=product(db))
        hits.append(ImageHit(len(hits) + 1, offer, similarity, None))
    return results.photo_results(db, hits, "beauty", similar=plan_similar)


def test_without_similar_products_only_the_same_one_comes(db, catalog):
    # Same product, very close, similar, and one too far to be shown at all.
    scores = [0.999, 0.85, 0.75, 0.6]
    found = photo_page(db, catalog, False, scores)
    assert [group.tier for group in found.groups] == [1]
    # Counted as the plan that has them would show them.
    assert found.similar_hidden == 2


def test_a_plan_with_similar_products_gets_them_all(db, catalog):
    found = photo_page(db, catalog, True, [0.999, 0.85, 0.75, 0.6])
    assert [group.tier for group in found.groups] == [1, 2, 3]
    assert found.similar_hidden == 0


def test_only_similar_ones_leave_a_count_and_nothing_else(db, catalog):
    found = photo_page(db, catalog, False, [0.85, 0.75])
    assert found.groups == () and found.best_tier == results.Tier.NOT_FOUND
    assert found.similar_hidden == 2


def test_no_category_listing_without_similar_products(db, catalog):
    publish(db, catalog)
    found = results.photo_results(db, [], "beauty", similar=False)
    assert found.groups == () and found.similar_hidden == 0
    assert results.photo_results(db, [], "beauty").groups


@pytest.mark.parametrize(
    "plan, gets_category",
    [("free", False), ("trial", False), ("debutant", False), ("pro", True),
     ("business", True)],
)
def test_a_photo_search_through_the_api(seller, db, catalog, plan, gets_category):
    # No photo is indexed: only the category listing can answer.
    publish(db, catalog)
    client = seller(plan)
    answer = client.post("/search/photo", content=encoded(picture(1))).json()
    assert bool(answer["groups"]) == gets_category
    if not gets_category:
        assert answer["best_tier"] == 5 and answer["offers_count"] == 0
        assert "synthetic" not in str(answer) and PHONE not in str(answer)


# --- One offer ----------------------------------------------------------------------


@pytest.mark.parametrize("plan", ["visitor", "free"])
def test_an_offer_page_without_comparison(seller, wired, db, catalog, plan):
    made = five_of_one_product(db, catalog)
    client = new_client() if plan == "visitor" else seller(plan)
    answer = client.get(f"/offers/{made[0]}").json()
    assert answer["offer"]["contact_phones"] == [PHONE]
    assert answer["other_offers"] == [] and answer["more_offers"] == 4


@pytest.mark.parametrize("plan", ["trial", "debutant", "pro"])
def test_an_offer_page_with_comparison(seller, db, catalog, plan):
    made = five_of_one_product(db, catalog)
    answer = seller(plan).get(f"/offers/{made[0]}").json()
    assert [o["id"] for o in answer["other_offers"]] == made[1:]
    assert answer["more_offers"] == 0
    assert contacts(answer["other_offers"]) == [[PHONE]] * 4


# --- Today --------------------------------------------------------------------------


def a_full_day(db, catalog, products=12):
    made = [publish(db, catalog, days_old=0.0001) for _ in range(products)]
    same = product(db)
    several = [
        publish(db, catalog, product_id=same, price=100 * n, days_old=0.00001 * (6 - n))
        for n in range(1, 6)
    ]
    return made, several


@pytest.mark.parametrize("plan", ["visitor", "free"])
def test_the_free_feed_stops_at_ten_products(seller, wired, db, catalog, plan):
    _, several = a_full_day(db, catalog)
    client = new_client() if plan == "visitor" else seller(plan)
    answer = client.get("/today?limit=50").json()
    assert len(answer["groups"]) == 10
    assert answer["limited"] is True and answer["next_offset"] is None
    assert answer["total_groups"] == 13
    # The newest product first, its three newest offers.
    first = answer["groups"][0]
    assert [o["id"] for o in first["offers"]] == several[::-1][:3]
    assert answer["cheapest_first"] is False
    assert all(
        o["contact_phones"] == [PHONE]
        for group in answer["groups"]
        for o in group["offers"]
    )
    for query in ("offset=10", "offset=1", "wilaya=16", "category=beauty"):
        refused = client.get(f"/today?{query}")
        assert refused.status_code == 403, query
        assert refused.json()["detail"]["code"] == "plan_required"


def test_a_short_free_day_is_not_limited(seller, db, catalog):
    publish(db, catalog, days_old=0.0001)
    answer = seller("free").get("/today").json()
    assert answer["limited"] is False and len(answer["groups"]) == 1


@pytest.mark.parametrize("plan", ["trial", "debutant"])
def test_the_whole_feed_without_filters(seller, db, catalog, plan):
    a_full_day(db, catalog)
    client = seller(plan)
    answer = client.get("/today?limit=50").json()
    assert len(answer["groups"]) == 13 and answer["limited"] is False
    assert len(answer["groups"][0]["offers"]) == 5
    assert client.get("/today?offset=10").status_code == 200
    assert client.get("/today?category=beauty").status_code == 403


@pytest.mark.parametrize("plan", ["pro", "business"])
def test_filters_come_with_pro(seller, db, catalog, plan):
    publish(db, catalog, days_old=0.0001)
    client = seller(plan)
    assert client.get("/today?category=beauty&wilaya=16").status_code == 200


def test_answers_are_never_kept_by_a_cache(seller, db, catalog):
    client = seller("free")
    for path in ("/today", "/search/text?q=sac", "/auth/me"):
        assert client.get(path).headers["cache-control"] == "no-store"
