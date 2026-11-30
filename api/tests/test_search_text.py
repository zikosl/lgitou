"""Normalisation, phonetic key, synonyms and search by name. SYNTHETIC offers."""

from decimal import Decimal

import pytest
from search_helpers_text import TextShop

from lguitou_api.search import synonyms
from lguitou_api.search.normalize import normalize, phonetic_key
from lguitou_api.search.results import Tier
from lguitou_api.search.text import EmptyQuery, Filters, concepts, text_results
from lguitou_api.search.textindex import index_titles


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        ("حَقِيبَةٌ", "حقيبه"),
        ("حـــقيبة", "حقيبه"),
        ("أحذية إلى آخر", "احذيه الي اخر"),
        ("مسؤول رئيسي", "مسوول رييسي"),
        ("الحقيبة", "حقيبه"),
        ("الو", "الو"),  # too short to lose the article
        ("Écouteurs À Fil", "ecouteurs a fil"),
        ("Œuf, T-Shirt!", "oeuf t shirt"),
        ("iPhone ١٥", "iphone 15"),
        ("sac 1200DA", "sac 1200"),
        ("صاك 1200 دج", "صاك 1200"),
        ("صاك 1200دج", "صاك 1200"),
        ("1200 د.ج", "1200"),
        ("da_zd dinar", "zd"),
        ("🔥  شنطة  ✅", "شنطه"),
        ("", ""),
    ],
)
def test_normalize(written, expected):
    assert normalize(written) == expected


def test_normalizing_twice_changes_nothing():
    for group in synonyms.GROUPS:
        for term in group:
            assert normalize(normalize(term)) == normalize(term)


@pytest.mark.parametrize(
    ("forms", "key"),
    [
        (("شنطة", "chanta", "shanta", "Chanta"), "shnt"),
        (("سبرديلة", "sbardila"), "sbrdl"),
        (("شارجور", "chargeur"), "shrjr"),
        (("ميكسور", "mixeur"), "mksr"),
        (("بلاندر", "blender"), "blndr"),
        (("قهوة", "9ahwa", "qahwa"), "qh"),
        (("حليب", "7lib"), "hlb"),
        (("خبز", "5obz", "khobz"), "khbz"),
        (("سماعات", "sma3at"), "smt"),
    ],
)
def test_arabic_and_latin_darija_share_a_key(forms, key):
    assert {phonetic_key(form) for form in forms} == {key}


@pytest.mark.parametrize(
    ("text", "key"),
    [("100", "100"), ("a15", "15"), ("iphone 13", "fn 13"), ("سبعة 7", "sb 7")],
)
def test_numbers_are_not_read_as_letters(text, key):
    assert phonetic_key(text) == key


def test_the_synonym_groups_are_clean():
    seen = {}
    for number, group in enumerate(synonyms.GROUPS):
        assert len(group) >= 2
        for term in group:
            norm = normalize(term)
            assert norm
            # One term never belongs to two groups.
            assert seen.setdefault(norm, number) == number, term


def test_seeded_synonyms_use_the_normalised_form(db):
    stored = db.execute("SELECT term, term_norm FROM synonyms").fetchall()

    assert stored and all(norm == normalize(term) for term, norm in stored)


SYNONYMS = {"حذاء رياضي": ("basket", "حذاء رياضي"), "sac": ("sac", "شنطه")}


def test_a_query_is_split_into_concepts():
    found = concepts("الحذاء الرياضي، Sac de nike 42 و a", SYNONYMS)

    assert [c.typed for c in found] == ["حذاء رياضي", "sac", "nike", "42"]
    assert [c.known for c in found] == [True, True, False, False]


def test_a_word_that_sounds_like_a_term_gets_its_synonyms():
    table = {"chanta": ("chanta", "sac")}

    (found,) = concepts("shanta", table)

    assert found.terms == ("shanta", "chanta", "sac") and not found.known


def test_concepts_are_unique_and_bounded():
    words = " ".join(f"mot{n}" for n in range(20))

    assert len(concepts(words, {})) == 8
    assert len(concepts("sac sac SAC", {})) == 1


@pytest.fixture
def shop(db) -> TextShop:
    return TextShop(db)


def search(shop, query, **filters):
    index_titles(shop.conn)
    return text_results(shop.conn, query, Filters(**filters))


def ids(found):
    return {offer.id for group in found.groups for offer in group.offers}


@pytest.mark.parametrize(
    "query",
    ["حقيبة", "الحقيبة", "شنطة", "صاك", "sac", "SAC", "sacoche", "chanta", "shanta"],
)
def test_a_bag_is_found_in_the_three_writings(shop, query):
    bag = shop.add("صاك نسائي جلد")
    shop.add("خلاط كهربائي")

    found = search(shop, query)

    assert ids(found) == {bag} and found.best_tier == Tier.SAME_PRODUCT


def test_a_french_title_answers_an_arabic_query(shop):
    charger = shop.add("Chargeur rapide Samsung")

    assert ids(search(shop, "شارجور")) == {charger}


def test_an_expression_of_two_words(shop):
    shoes = shop.add("سبرديلة رجالية")
    shop.add("حذاء كلاسيك")

    assert ids(search(shop, "حذاء رياضي")) == {shoes}


def test_a_plural_is_found(shop):
    socks = shop.add("Chaussettes coton")

    assert ids(search(shop, "chaussette")) == {socks}


def test_the_phonetic_key_finds_an_unknown_word(shop):
    offer = shop.add("بلاستيك")

    found = search(shop, "blastik")

    assert ids(found) == {offer} and found.best_tier == Tier.SAME_PRODUCT


@pytest.mark.parametrize(
    ("query", "tier"),
    [
        ("ventilatuer", Tier.SAME_PRODUCT),  # vowels only: same sounds
        ("vetilateur", Tier.VERY_CLOSE),  # a consonant is missing: resemblance
    ],
)
def test_a_misspelling_is_still_found(shop, query, tier):
    offer = shop.add("ventilateur portable")

    found = search(shop, query)

    assert ids(found) == {offer} and found.best_tier == tier


def test_half_of_the_words_with_the_first_one_is_similar(shop):
    both = shop.add("sac noir")
    first = shop.add("sac rouge")
    shop.add("pantalon noir")

    found = search(shop, "sac noir")

    tiers = {offer.id: group.tier for group in found.groups for offer in group.offers}
    assert tiers == {both: Tier.SAME_PRODUCT, first: Tier.SIMILAR}


def test_nothing_found(shop):
    shop.add("sac noir")
    shop.add(None)

    found = search(shop, "tracteur")

    assert found.best_tier == Tier.NOT_FOUND and found.groups == ()


def test_naming_a_category_lists_it(shop):
    offer = shop.add("Rouge mat", category="beauty")
    shop.add("sac noir", category="clothing")

    for query in ("تجميل", "beauté"):
        found = search(shop, query)
        assert (found.best_tier, found.category) == (Tier.SAME_CATEGORY, "beauty")
        assert ids(found) == {offer}


def test_hidden_old_and_removed_offers_never_show(shop):
    visible = shop.add("sac")
    shop.add("sac", status="hidden")
    shop.add("sac", days_old=61)
    leaving = shop.channel()
    shop.add("sac", channel=leaving)
    shop.conn.execute(
        "UPDATE channels SET status = 'removed' WHERE id = %s", (leaving,)
    )

    assert ids(search(shop, "sac")) == {visible}


def test_old_offers_only_when_nothing_newer(shop):
    old = shop.add("montre", days_old=45)

    assert search(shop, "montre").only_old

    fresh = shop.add("montre", days_old=2)
    found = search(shop, "montre")
    assert ids(found) == {fresh} and old not in ids(found) and not found.only_old


def test_a_recent_offer_with_a_price_ranks_first(shop):
    plain = shop.add("montre", days_old=20)
    better = shop.add("montre", days_old=1, price=900)

    found = search(shop, "montre")

    assert [group.offers[0].id for group in found.groups] == [better, plain]


def test_a_product_group_brings_its_other_offers(shop):
    product = shop.conn.execute("INSERT INTO products DEFAULT VALUES RETURNING id").fetchone()[0]
    named = shop.add("montre", product=product, price=900)
    unnamed = shop.add(None, product=product, price=700)

    (group,) = search(shop, "montre").groups

    assert [offer.id for offer in group.offers] == [unnamed, named]
    assert group.sellers == 2


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ({"wilaya": 19}, {"a"}),
        ({"category": "beauty"}, {"b"}),
        ({"min_price": Decimal(500)}, {"b"}),
        ({"max_price": Decimal(500)}, {"a"}),
        ({"days": 7}, {"a", "b"}),
        ({"days": 30}, {"a", "b", "c"}),
        ({"wilaya": 31}, set()),
    ],
)
def test_filters(shop, filters, expected):
    offers = {
        "a": shop.add("montre", wilaya=19, price=300),
        "b": shop.add("montre", category="beauty", price=800),
        "c": shop.add("montre", days_old=10),
    }

    found = search(shop, "montre", **filters)

    shown = {name for name, offer in offers.items() if offer in ids(found)}
    if filters == {"category": "beauty"}:
        assert found.best_tier == Tier.SAME_PRODUCT
    assert shown == expected


@pytest.mark.parametrize(
    "query", ["", "   ", "و من de", "!!!", "🔥", "a"]
)
def test_a_query_without_words_is_refused(db, query):
    with pytest.raises(EmptyQuery):
        text_results(db, query)


@pytest.mark.parametrize(
    "query",
    ["sac' | !x & (y", "sac:*", "'; DROP TABLE offers; --", "100% _sac_", "\\"],
)
def test_operators_typed_by_a_user_are_only_text(shop, query):
    shop.add("sac noir")

    index_titles(shop.conn)
    try:
        text_results(shop.conn, query)
    except EmptyQuery:
        pass
    assert shop.conn.execute("SELECT count(*) FROM offers").fetchone()[0] == 1


def test_titles_are_indexed_once_and_again_after_a_change(shop):
    offer = shop.add("Sac Noir")
    shop.add(None)

    assert index_titles(shop.conn) == 1
    assert index_titles(shop.conn) == 0
    row = shop.conn.execute(
        "SELECT title_norm, phonetic_key FROM offers WHERE id = %s", (offer,)
    ).fetchone()
    assert row == ("sac noir", "sk nr")
    shop.conn.execute(
        "UPDATE offers SET title = '🔥', title_norm = NULL, phonetic_key = NULL "
        "WHERE id = %s", (offer,)
    )
    assert index_titles(shop.conn) == 1
    assert index_titles(shop.conn) == 0


# Endpoint.


@pytest.fixture
def client(db, connect):
    from fastapi.testclient import TestClient

    from lguitou_api.main import app
    from lguitou_api.search import api

    def connection():
        yield connect()

    app.dependency_overrides[api.connection] = connection
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_the_endpoint_returns_offers_and_logs_the_words(shop, client):
    offer = shop.add("صاك جلد", price=900)
    index_titles(shop.conn)

    body = client.get("/search/text", params={"q": "  chanta ", "days": 7}).json()

    assert body["best_tier"] == 1 and body["offers_count"] == 1
    result = body["groups"][0]["offers"][0]
    assert result["id"] == offer and result["channel"] and result["post_url"]
    assert body["groups"][0]["similarity"] is None
    row = shop.conn.execute(
        "SELECT kind, query_text, best_tier, results_count, counted FROM searches"
    ).fetchall()
    assert row == [("name", "chanta", 1, 1, False)]


@pytest.mark.parametrize(
    ("params", "status"),
    [
        ({}, 400),
        ({"q": "  "}, 400),
        ({"q": "!!"}, 400),
        ({"q": "x" * 201}, 400),
        ({"q": "sac", "days": 8}, 400),
        ({"q": "sac", "category": "cars"}, 400),
        ({"q": "sac", "wilaya": 0}, 422),
        ({"q": "sac", "min_price": -1}, 422),
        ({"q": "sac", "max_price": "nan"}, 422),
    ],
)
def test_the_endpoint_refuses_bad_requests(db, client, params, status):
    assert client.get("/search/text", params=params).status_code == status
    assert db.execute("SELECT count(*) FROM searches").fetchone()[0] == 0


def test_a_null_byte_is_not_an_error(db, client):
    assert client.get("/search/text", params={"q": "sac\x00noir"}).status_code == 200
