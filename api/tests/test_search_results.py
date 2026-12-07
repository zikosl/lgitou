"""Clustering, tiers and the result page. Synthetic vectors on the test database."""

import math
from decimal import Decimal

import pytest

pytest.importorskip("PIL")

from search_helpers import Catalog  # noqa: E402

from lguitou_api.search import settings  # noqa: E402
from lguitou_api.search.category import CategoryGuesser  # noqa: E402
from lguitou_api.search.cluster import cluster_offers  # noqa: E402
from lguitou_api.search.nearest import nearest_images  # noqa: E402
from lguitou_api.search.results import Tier, photo_results, tier_of  # noqa: E402
from lguitou_api.search.vectors import to_pgvector  # noqa: E402


def vector(similarity: float = 1.0, axis: int = 1) -> list[float]:
    """A unit vector whose cosine with ``vector()`` is ``similarity``."""
    values = [0.0] * 512
    values[0] = similarity
    values[axis] = math.sqrt(max(0.0, 1 - similarity * similarity))
    return values


def apart(axis: int) -> list[float]:
    """Unrelated to ``vector()`` and to the other axes."""
    return vector(0.0, axis)


# Hashes that share nothing with each other.
HASHES = ["0" * 64, "1" * 64, "01" * 32, "10" * 32, "0011" * 16]


class Shop(Catalog):
    def add(
        self, emb, *, channel=None, days_old=1, price=None, unit=None, units=None,
        phash=None, category=None, status="active",
    ) -> int:
        channel = channel or self.channel()
        post = self.post(channel, days_old=days_old)
        offer = self.offer(post, status=status)
        self.conn.execute(
            "UPDATE offers SET price_dzd = %s, price_unit = %s, units_per_price = %s, "
            "category_id = (SELECT id FROM categories WHERE slug = %s) WHERE id = %s",
            (price, unit, units, category, offer),
        )
        image = self.photo(post, f"synthetic {offer}".encode(), offer=offer)
        if emb is not None:
            self.conn.execute(
                "UPDATE offer_images SET clip_emb = %s::vector, phash = %s::bit(64) "
                "WHERE id = %s",
                (to_pgvector(emb), phash, image),
            )
        return offer

    def product_of(self, *offers) -> list:
        found = dict(
            self.conn.execute("SELECT id, product_id FROM offers").fetchall()
        )
        return [found[offer] for offer in offers]


@pytest.fixture
def shop(db) -> Shop:
    return Shop(db)


def search(db, emb=None, phash=None, category=None):
    return photo_results(db, nearest_images(db, emb or vector(), phash), category)


def ids(results):
    return [[offer.id for offer in group.offers] for group in results.groups]


# Clustering.


def test_close_photos_share_a_product_and_others_do_not(db, shop):
    first = shop.add(vector())
    close = shop.add(vector(0.95))
    far = shop.add(vector(0.85, axis=2))

    result = cluster_offers(db)

    one, two, three = shop.product_of(first, close, far)
    assert one == two != three
    assert (result.created, result.joined) == (2, 1)


def test_the_centroid_is_the_mean_of_the_photos(db, shop):
    shop.add(vector())
    shop.add(vector(0.96))

    cluster_offers(db)

    similarity = db.execute(
        "SELECT 1 - (centroid <=> %s::halfvec) FROM products", (to_pgvector(vector()),)
    ).fetchone()[0]
    # Half precision in the database.
    assert similarity == pytest.approx(math.cos(math.acos(0.96) / 2), abs=1e-3)


def test_a_nearly_identical_hash_is_enough(db, shop):
    first = shop.add(vector(), phash=HASHES[0])
    copy = shop.add(apart(3), phash="1" * 4 + "0" * 60)
    # 5 bits from the first, 9 from the copy: past the limit of 4 (docs/review/g7.md).
    other = shop.add(apart(4), phash="0" * 59 + "1" * 5)

    cluster_offers(db)

    one, two, three = shop.product_of(first, copy, other)
    assert one == two != three


def test_known_categories_that_differ_are_never_merged(db, shop):
    first = shop.add(vector(), phash=HASHES[0], category="clothing")
    second = shop.add(vector(), phash=HASHES[0], category="beauty")
    unknown = shop.add(vector(), phash=HASHES[0])

    cluster_offers(db)

    one, two, three = shop.product_of(first, second, unknown)
    assert one != two and three in (one, two)


def test_a_second_run_changes_nothing(db, shop):
    shop.add(vector())
    cluster_offers(db)

    result = cluster_offers(db)

    assert (result.created, result.joined, result.refreshed, result.removed) == (0, 0, 0, 0)


def test_hidden_and_unindexed_offers_stay_alone(db, shop):
    hidden = shop.add(vector(), status="hidden")
    unindexed = shop.add(None)

    cluster_offers(db)

    assert shop.product_of(hidden, unindexed) == [None, None]


def test_empty_centroids_are_recomputed_and_empty_products_removed(db, shop):
    kept = shop.add(vector())
    cluster_offers(db)
    db.execute("UPDATE products SET centroid = NULL")
    db.execute("INSERT INTO products (title) VALUES ('synthetic')")

    result = cluster_offers(db)

    assert (result.refreshed, result.removed) == (1, 1)
    assert db.execute("SELECT count(centroid), count(*) FROM products").fetchone() == (1, 1)
    assert shop.product_of(kept) != [None]


def test_a_product_takes_the_title_of_a_remaining_offer(db, shop):
    first = shop.add(vector(), days_old=3)
    second = shop.add(vector(0.99))
    db.execute("UPDATE offers SET title = 'ancien' WHERE id = %s", (first,))
    db.execute("UPDATE offers SET title = 'nouveau' WHERE id = %s", (second,))
    cluster_offers(db)
    title = "SELECT title FROM products"
    assert db.execute(title).fetchone()[0] == "ancien"
    cluster_offers(db)
    assert db.execute(title).fetchone()[0] == "ancien"

    db.execute("DELETE FROM offers WHERE id = %s", (first,))
    cluster_offers(db)

    assert db.execute(title).fetchone()[0] == "nouveau"


def test_a_withdrawn_channel_leaves_its_groups(db, shop):
    leaving = shop.channel()
    gone = shop.add(vector(), channel=leaving)
    kept = shop.add(vector())
    cluster_offers(db)

    db.execute("UPDATE channels SET ai_consent_at = NULL WHERE id = %s", (leaving,))

    assert shop.product_of(gone) == [None]
    assert shop.product_of(kept) != [None]


# Tiers.


@pytest.mark.parametrize(
    ("similarity", "distance", "tier"),
    [
        (0.90, None, Tier.SAME_PRODUCT),
        (0.8999, None, Tier.VERY_CLOSE),
        (0.80, 5, Tier.VERY_CLOSE),
        (0.7999, None, Tier.SIMILAR),
        (0.70, None, Tier.SIMILAR),
        (0.6999, None, None),
        (0.10, 4, Tier.SAME_PRODUCT),
    ],
)
def test_the_tier_limits(similarity, distance, tier):
    assert tier_of(similarity, distance) == tier


def test_groups_come_by_tier(db, shop):
    similar = shop.add(vector(0.75, axis=2))
    same = shop.add(vector(0.99, axis=3))
    close = shop.add(vector(0.85, axis=4))
    shop.add(vector(0.5, axis=5))
    cluster_offers(db)

    results = search(db)

    assert results.best_tier == Tier.SAME_PRODUCT
    assert [group.tier for group in results.groups] == [1, 2, 3]
    assert ids(results) == [[same], [close], [similar]]


def test_a_matched_product_brings_all_its_offers_cheapest_first(db, shop):
    channel = [shop.channel() for _ in range(6)]
    dozen = shop.add(vector(), channel=channel[0], price=1200, unit="dozen")  # 100
    piece = shop.add(vector(0.97), channel=channel[1], price=90, unit="piece")  # 90
    carton = shop.add(
        vector(0.97), channel=channel[2], price=2400, unit="carton", units=30
    )  # 80
    unknown = shop.add(vector(0.97), channel=channel[3], price=50, unit="carton")
    private = shop.add(vector(0.97), channel=channel[4])
    kilo = shop.add(vector(0.97), channel=channel[5], price=10, unit="kg")
    cluster_offers(db)

    results = search(db)

    (group,) = results.groups
    assert ids(results) == [[carton, piece, dozen, kilo, unknown, private]]
    assert group.sellers == 6
    assert group.offers[0].piece_price == Decimal(80)


def test_the_contact_and_the_source_are_always_there(db, shop):
    channel = shop.channel()
    shop.add(vector(), channel=channel)
    db.execute(
        "UPDATE offers SET contact_phone = '+213550000000', contact_handle = '@synthetic'"
    )

    offer = search(db).groups[0].offers[0]

    assert (offer.contact_phone, offer.contact_handle) == ("+213550000000", "@synthetic")
    assert offer.channel == "canal_test_1"
    assert offer.post_url == "https://t.me/canal_test_1/1"


def test_a_channel_shows_its_latest_publication_only(db, shop):
    channel = shop.channel()
    shop.add(vector(), channel=channel, days_old=10, price=100, unit="piece")
    newer = shop.add(vector(), channel=channel, days_old=2, price=150, unit="piece")
    cluster_offers(db)

    assert ids(search(db)) == [[newer]]


def test_old_offers_give_way_to_newer_ones(db, shop):
    shop.add(vector(), days_old=45, price=10, unit="piece")
    fresh = shop.add(vector(0.85, axis=2), days_old=3)
    cluster_offers(db)

    results = search(db)

    assert ids(results) == [[fresh]] and not results.only_old
    assert results.best_tier == Tier.VERY_CLOSE


def test_only_old_offers_are_shown_and_flagged(db, shop):
    old = shop.add(vector(), days_old=31)
    shop.add(vector(), days_old=61)
    cluster_offers(db)

    results = search(db)

    assert ids(results) == [[old]] and results.only_old
    offer = results.groups[0].offers[0]
    assert offer.old and offer.age_days == 31


def test_without_a_similar_photo_the_category_is_listed(db, shop):
    older = shop.add(apart(2), days_old=5, category="beauty")
    newer = shop.add(apart(3), days_old=1, category="beauty")
    from_channel = shop.channel()
    db.execute(
        "UPDATE channels SET category_id = "
        "(SELECT id FROM categories WHERE slug = 'beauty') WHERE id = %s",
        (from_channel,),
    )
    inherited = shop.add(None, channel=from_channel, days_old=3)
    shop.add(apart(4), category="clothing")
    cluster_offers(db)

    results = search(db, category="beauty")

    assert results.best_tier == Tier.SAME_CATEGORY and results.category == "beauty"
    assert ids(results) == [[newer], [inherited], [older]]
    assert all(group.similarity is None for group in results.groups)


@pytest.mark.parametrize("category", [None, "kids", "unknown-slug"])
def test_nothing_found(db, shop, category):
    shop.add(apart(2), category="beauty")

    results = search(db, category=category)

    assert results.best_tier == Tier.NOT_FOUND and results.groups == ()
    assert not results.only_old


def test_the_page_is_bounded(db, shop):
    channel = shop.channel()
    for _ in range(settings.MAX_GROUPS + 5):
        shop.add(vector(), channel=channel)

    assert len(search(db).groups) == settings.MAX_GROUPS


# Category of the search photo.


def test_zero_shot_category():
    guesser = CategoryGuesser(
        {"beauty": vector(0.0, 1), "clothing": vector(0.0, 2), "other": vector(0.0, 3)}
    )

    assert guesser.guess(vector(0.0, 1)) == "beauty"
    assert guesser.guess(vector(0.0, 3)) is None  # "other" is not an answer
    assert guesser.guess(vector()) is None  # equally far from all


def test_zero_shot_prompts_cover_the_seeded_categories(db):
    slugs = {row[0] for row in db.execute("SELECT slug FROM categories")}

    assert set(settings.CATEGORY_PROMPTS) == slugs


def test_the_guesser_asks_the_embedder_for_one_vector_per_prompt():
    class Texts:
        def embed_texts(self, texts):
            self.texts = texts
            return [vector(0.0, n + 1) for n in range(len(texts))]

    embedder = Texts()
    guesser = CategoryGuesser.from_embedder(embedder)

    assert embedder.texts == list(settings.CATEGORY_PROMPTS.values())
    assert guesser.guess(vector(0.0, 1)) == next(iter(settings.CATEGORY_PROMPTS))
