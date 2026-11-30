"""Indexing and nearest photos, on the test database with a fake embedder.

The consent rules come from docs/decisions/0005 and apply with LEGAL_GATE=on
(off by default, 0007). Withdrawing an agreement erases what was computed.
"""

import psycopg
import pytest

pytest.importorskip("PIL")
pytest.importorskip("imagehash")

from search_helpers import Catalog, FakeEmbedder, encoded, picture  # noqa: E402

from lguitou_api.config import legal_gate  # noqa: E402
from lguitou_api.search import index  # noqa: E402
from lguitou_api.search.images import phash_bits  # noqa: E402
from lguitou_api.search.index import index_images  # noqa: E402
from lguitou_api.search.nearest import nearest_images  # noqa: E402
from lguitou_api.storage import LocalStorage  # noqa: E402

TEXT_VECTOR = "[" + ",".join(["0.5"] * 1024) + "]"


@pytest.fixture
def catalog(db) -> Catalog:
    return Catalog(db)


def _photo(catalog, seed, *, channel=None, days_old=1, offer_status="active"):
    """One offer with one photo. Returns (image id, offer id)."""
    channel = channel or catalog.channel()
    post = catalog.post(channel, days_old=days_old)
    offer = catalog.offer(post, status=offer_status)
    return catalog.photo(post, encoded(picture(seed)), offer=offer), offer


def _indexed(db) -> set[int]:
    rows = db.execute("SELECT id FROM offer_images WHERE clip_emb IS NOT NULL")
    return {row[0] for row in rows}


def _recording(catalog):
    keys = []

    def read(key):
        keys.append(key)
        return catalog.read(key)

    return read, keys


def test_only_agreed_visible_and_recent_photos_are_read(db, catalog):
    allowed, _ = _photo(catalog, 1)
    paused, _ = _photo(catalog, 2, channel=catalog.channel(status="paused"))
    _photo(catalog, 3, channel=catalog.channel(consent=False))
    _photo(catalog, 4, channel=catalog.channel(status="pending"))
    _photo(catalog, 5, days_old=61)
    removed = catalog.channel()
    _photo(catalog, 6, channel=removed)
    db.execute("UPDATE channels SET status = 'removed' WHERE id = %s", (removed,))
    read, keys = _recording(catalog)

    result = index_images(db, read, FakeEmbedder(), gate=True)

    assert (result.indexed, result.failed) == (2, 0)
    assert _indexed(db) == {allowed, paused}
    # The others are not even opened.
    assert len(keys) == 2


def test_without_any_agreement_the_model_is_never_called(db, catalog):
    _photo(catalog, 1, channel=catalog.channel(consent=False))
    embedder = FakeEmbedder()

    result = index_images(db, catalog.read, embedder, gate=True)

    assert result == index.IndexResult(0, 0)
    assert embedder.batches == []


def test_with_the_gate_a_photo_older_than_the_agreement_waits(db, catalog):
    channel = catalog.channel()
    after, _ = _photo(catalog, 1, channel=channel, days_old=1)
    _photo(catalog, 2, channel=channel, days_old=3)
    db.execute("UPDATE channels SET ai_consent_at = now() - interval '2 days'")

    index_images(db, catalog.read, FakeEmbedder(), gate=True)

    assert _indexed(db) == {after}


def test_without_the_gate_no_agreement_is_needed(db, catalog):
    silent, _ = _photo(catalog, 1, channel=catalog.channel(consent=False))
    _photo(catalog, 2, channel=catalog.channel(status="pending", consent=False))
    _photo(catalog, 3, channel=catalog.channel(consent=False), days_old=61)

    result = index_images(db, catalog.read, FakeEmbedder())

    # Status and age still apply.
    assert (result.indexed, result.failed) == (1, 0)
    assert _indexed(db) == {silent}


def test_without_the_gate_a_removed_channel_stores_nothing(db, connect, catalog):
    _photo(catalog, 1, channel=catalog.channel(consent=False))
    other = connect()
    embedder = FakeEmbedder()
    embedder.on_embed = lambda: other.execute("UPDATE channels SET status = 'removed'")

    assert index_images(db, catalog.read, embedder).indexed == 0
    assert _indexed(db) == set()


@pytest.mark.parametrize(
    ("value", "gate"), [(None, False), ("", False), ("off", False), (" ON ", True)]
)
def test_the_gate_is_off_unless_switched_on(monkeypatch, value, gate):
    if value is None:
        monkeypatch.delenv("LEGAL_GATE", raising=False)
    else:
        monkeypatch.setenv("LEGAL_GATE", value)

    assert legal_gate() is gate


@pytest.mark.parametrize("value", ["oui", "1", "of"])
def test_an_unknown_gate_value_is_refused(monkeypatch, capsys, value):
    monkeypatch.setenv("LEGAL_GATE", value)

    with pytest.raises(ValueError):
        legal_gate()
    assert index.main([]) == 1
    assert "LEGAL_GATE" in capsys.readouterr().err


def test_hash_and_vector_are_stored(db, catalog):
    image_id, _ = _photo(catalog, 1)

    index_images(db, catalog.read, FakeEmbedder())

    phash, size = db.execute(
        "SELECT phash::text, vector_dims(clip_emb) FROM offer_images WHERE id = %s",
        (image_id,),
    ).fetchone()
    assert phash == phash_bits(picture(1)) and size == 512


def test_a_second_run_only_retries_what_failed(db, catalog):
    good, _ = _photo(catalog, 1)
    channel = catalog.channel()
    post = catalog.post(channel)
    missing = catalog.photo(post, None)
    broken = catalog.photo(post, b"not a picture", number=1)

    first = index_images(db, catalog.read, FakeEmbedder())
    second = index_images(db, catalog.read, FakeEmbedder())

    assert (first.indexed, first.failed) == (1, 2)
    assert (second.indexed, second.failed) == (0, 2)
    assert _indexed(db) == {good} and missing != broken


def test_a_photo_that_fails_three_times_is_left_alone(db, catalog):
    post = catalog.post(catalog.channel())
    catalog.photo(post, b"not a picture")
    read, keys = _recording(catalog)

    runs = [index_images(db, read, FakeEmbedder()) for _ in range(5)]

    assert [(r.failed, r.given_up) for r in runs] == [
        (1, 0), (1, 0), (1, 1), (0, 0), (0, 0),
    ]
    assert len(keys) == index.MAX_ATTEMPTS


def test_a_new_file_is_tried_again(db, catalog):
    post = catalog.post(catalog.channel())
    image = catalog.photo(post, b"not a picture")
    for _ in range(index.MAX_ATTEMPTS):
        index_images(db, catalog.read, FakeEmbedder())
    data = encoded(picture(1))
    key = "1/aa/" + "a" * 64 + ".png"
    catalog.files[key] = data
    db.execute(
        "UPDATE offer_images SET storage_key = %s, content_sha256 = %s WHERE id = %s",
        (key, "a" * 64, image),
    )

    assert index_images(db, catalog.read, FakeEmbedder()).indexed == 1
    assert db.execute("SELECT embed_attempts FROM offer_images").fetchone()[0] == 0


def test_limit_counts_failures_too(db, catalog):
    channel = catalog.channel()
    post = catalog.post(channel)
    catalog.photo(post, None)
    for number in range(1, 20):
        catalog.photo(post, encoded(picture(number)), number=number)
    embedder = FakeEmbedder()

    result = index_images(db, catalog.read, embedder, limit=18)

    assert (result.indexed, result.failed) == (17, 1)
    assert embedder.batches == [15, 2]


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE offer_images SET content_sha256 = repeat('f', 64)",
        "UPDATE channels SET ai_consent_at = NULL",
        "UPDATE channels SET status = 'removed'",
    ],
    ids=["photo replaced", "agreement withdrawn", "channel removed"],
)
def test_a_change_during_the_computation_stores_nothing(db, connect, catalog, change):
    _photo(catalog, 1)
    other = connect()
    embedder = FakeEmbedder()
    embedder.on_embed = lambda: other.execute(change)

    result = index_images(db, catalog.read, embedder, gate=True)

    assert result.indexed == 0 and _indexed(db) == set()


def test_an_agreement_needs_a_reference(db, catalog):
    channel = catalog.channel(consent=False)

    for ref in (None, "   "):
        with pytest.raises(psycopg.errors.CheckViolation):
            db.execute(
                "UPDATE channels SET ai_consent_at = now(), ai_consent_ref = %s "
                "WHERE id = %s",
                (ref, channel),
            )


@pytest.mark.parametrize(
    "change",
    ["ai_consent_at = NULL", "status = 'removed'"],
    ids=["agreement withdrawn", "channel removed"],
)
def test_withdrawing_an_agreement_erases_what_was_computed(db, catalog, change):
    leaving, staying = catalog.channel(), catalog.channel()
    gone_image, gone_offer = _photo(catalog, 1, channel=leaving)
    kept_image, kept_offer = _photo(catalog, 2, channel=staying)
    index_images(db, catalog.read, FakeEmbedder())
    product = db.execute(
        "INSERT INTO products (centroid) SELECT clip_emb FROM offer_images "
        "WHERE id = %s RETURNING id",
        (gone_image,),
    ).fetchone()[0]
    db.execute(
        "UPDATE offers SET product_id = %s, text_emb = %s::vector", (product, TEXT_VECTOR)
    )

    db.execute(f"UPDATE channels SET {change} WHERE id = %s", (leaving,))

    images = db.execute(
        "SELECT id, phash IS NULL, clip_emb IS NULL FROM offer_images ORDER BY id"
    ).fetchall()
    assert images == [(gone_image, True, True), (kept_image, False, False)]
    texts = dict(db.execute("SELECT id, text_emb IS NULL FROM offers").fetchall())
    assert texts == {gone_offer: True, kept_offer: False}
    assert db.execute("SELECT centroid IS NULL FROM products").fetchone()[0]


def _search(db, seed, **options):
    image = picture(seed)
    return nearest_images(db, FakeEmbedder.vector(image), phash_bits(image), **options)


def test_the_same_photo_comes_first(db, catalog):
    same = _photo(catalog, 1)
    _photo(catalog, 2)
    _photo(catalog, 3)
    index_images(db, catalog.read, FakeEmbedder())

    hits = _search(db, 1)

    assert (hits[0].image_id, hits[0].offer_id) == same
    assert hits[0].similarity == pytest.approx(1.0, abs=1e-5)
    assert hits[0].phash_distance == 0
    assert [hit.similarity for hit in hits] == sorted(
        (hit.similarity for hit in hits), reverse=True
    )
    assert len(hits) == 3


def test_hidden_offers_old_offers_and_removed_channels_never_show(db, catalog):
    visible, _ = _photo(catalog, 1)
    _photo(catalog, 1, offer_status="hidden")
    _, old = _photo(catalog, 1)
    leaving = catalog.channel()
    _photo(catalog, 1, channel=leaving)
    catalog.photo(catalog.post(catalog.channel()), encoded(picture(1)))  # no offer yet
    index_images(db, catalog.read, FakeEmbedder())
    db.execute(
        "UPDATE offers SET posted_at = now() - interval '61 days' WHERE id = %s", (old,)
    )
    db.execute("UPDATE channels SET status = 'removed' WHERE id = %s", (leaving,))

    assert [hit.image_id for hit in _search(db, 1)] == [visible]


def test_identical_hashes_are_returned_beyond_the_vector_limit(db, catalog):
    twins = {_photo(catalog, 1)[0], _photo(catalog, 1)[0]}
    _photo(catalog, 2)
    index_images(db, catalog.read, FakeEmbedder())

    hits = _search(db, 1, limit=1)

    assert {hit.image_id for hit in hits} == twins


def test_a_search_photo_without_hash_uses_the_vector_only(db, catalog):
    _photo(catalog, 1)
    _photo(catalog, 2)
    index_images(db, catalog.read, FakeEmbedder())

    hits = nearest_images(db, FakeEmbedder.vector(picture(1)), None, limit=1)

    assert len(hits) == 1 and hits[0].phash_distance is None


def test_storage_keys_cannot_leave_the_images_folder(tmp_path):
    read = LocalStorage(tmp_path).get
    key = "7/ab/" + "a" * 64 + ".jpg"
    target = tmp_path / "7" / "ab"
    target.mkdir(parents=True)
    (target / ("a" * 64 + ".jpg")).write_bytes(b"synthetic")

    assert read(key) == b"synthetic"
    for bad in ("../secret", "7/ab/../../x.jpg", "/etc/passwd", key + "/..", ""):
        with pytest.raises(ValueError):
            read(bad)


def test_the_command_stops_without_weights(monkeypatch, capsys):
    monkeypatch.delenv("CLIP_WEIGHTS", raising=False)
    monkeypatch.delenv("CLIP_WEIGHTS_SHA256", raising=False)

    assert index.main([]) == 1
    assert "CLIP_WEIGHTS" in capsys.readouterr().err
