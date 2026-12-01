"""The search endpoints on the test database, with a fake embedder. SYNTHETIC."""

import tempfile

import pytest

pytest.importorskip("PIL")
pytest.importorskip("imagehash")

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402
from search_helpers import Catalog, FakeEmbedder, encoded, picture  # noqa: E402

from lguitou_api.main import app  # noqa: E402
from lguitou_api.search import api, images  # noqa: E402
from lguitou_api.search.cluster import cluster_offers  # noqa: E402
from lguitou_api.search.index import index_images  # noqa: E402


class Guesser:
    def __init__(self):
        self.answer = None

    def guess(self, vector):
        return self.answer


@pytest.fixture
def engine():
    return api.PhotoEngine(FakeEmbedder(), Guesser())


@pytest.fixture
def files(tmp_path):
    return tmp_path / "images"


@pytest.fixture
def client(db, connect, engine, files):
    def connection():
        yield connect()

    app.dependency_overrides.update(
        {
            api.connection: connection,
            api.photo_engine: lambda: engine,
            api.images_dir: lambda: files,
        }
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def catalog(db) -> Catalog:
    return Catalog(db)


def publish(db, catalog, image, *, price=None, channel=None, days_old=1):
    """One indexed offer with this photo."""
    channel = channel or catalog.channel()
    post = catalog.post(channel, days_old=days_old)
    offer = catalog.offer(post, title="منتج تجريبي")
    catalog.photo(post, encoded(image), offer=offer)
    db.execute(
        "UPDATE offers SET price_dzd = %s::numeric, "
        "price_unit = CASE WHEN %s::numeric IS NULL THEN NULL ELSE 'piece' END, "
        "contact_phone = '+213550000000, +213660000000' WHERE id = %s",
        (price, price, offer),
    )
    index_images(db, catalog.read, FakeEmbedder())
    cluster_offers(db)
    return offer


def post_photo(client, image, **params):
    data = image if isinstance(image, bytes) else encoded(image)
    return client.post("/search/photo", content=data, params=params)


def test_a_photo_search_returns_offers_with_source_and_contact(db, catalog, client):
    cheap = publish(db, catalog, picture(1), price=300)
    dear = publish(db, catalog, picture(1), price=450)
    publish(db, catalog, picture(2))

    response = post_photo(client, picture(1))

    assert response.status_code == 200
    body = response.json()
    assert body["best_tier"] == 1 and body["only_old"] is False
    first = body["groups"][0]
    assert (first["tier"], first["sellers"]) == (1, 2)
    assert [offer["id"] for offer in first["offers"]] == [cheap, dear]
    offer = first["offers"][0]
    assert offer["price_dzd"] == 300 and offer["piece_price_dzd"] == 300
    assert offer["channel"].startswith("canal_test_")
    assert offer["post_url"].startswith(f"https://t.me/{offer['channel']}/")
    assert offer["contact_phones"] == ["+213550000000", "+213660000000"]
    assert offer["image_url"].startswith("/images/1/")


def test_an_offer_without_price_still_has_its_contact(db, catalog, client):
    publish(db, catalog, picture(1))

    offer = post_photo(client, picture(1)).json()["groups"][0]["offers"][0]

    assert offer["price_dzd"] is None and offer["contact_phones"]


def test_the_crop_is_what_is_searched(db, catalog, client):
    wanted = publish(db, catalog, picture(1))
    # An "advert": the product in the left half of a bigger screenshot.
    screenshot = Image.new("RGB", (192, 96), (255, 255, 255))
    screenshot.paste(picture(1), (0, 0))

    body = post_photo(client, screenshot, left=0, top=0, width=0.5, height=1).json()

    assert body["best_tier"] == 1
    assert body["groups"][0]["offers"][0]["id"] == wanted


@pytest.mark.parametrize(
    ("data", "params", "status", "code"),
    [
        (b"", {}, 400, "empty_file"),
        (b"not a photo", {}, 400, "bad_image"),
        (encoded(picture(1), "GIF"), {}, 400, "bad_image"),
        (encoded(picture(1)), {"left": 0.1}, 400, "bad_crop"),
        (encoded(picture(1)), {"left": 0, "top": 0, "width": 2, "height": 1}, 400, "bad_crop"),
        (encoded(picture(1)), {"left": 0, "top": 0, "width": "nan", "height": 1}, 400, "bad_crop"),
        (encoded(picture(1)), {"left": 0, "top": 0, "width": 0.05, "height": 1}, 400, "bad_crop"),
    ],
)
def test_a_wrong_file_or_crop_is_refused(db, client, data, params, status, code):
    response = post_photo(client, data, **params)

    assert response.status_code == status
    assert response.json() == {"detail": {"code": code}}
    assert db.execute("SELECT count(*) FROM searches").fetchone()[0] == 0


def test_a_file_too_large_is_refused(client, monkeypatch):
    monkeypatch.setattr(images, "MAX_FILE_BYTES", 100)

    declared = post_photo(client, picture(1))
    # Without a declared length, the limit applies while reading.
    streamed = client.post("/search/photo", content=iter([b"x" * 60, b"x" * 60]))

    for response in (declared, streamed):
        assert response.status_code == 413
        assert response.json()["detail"]["code"] == "file_too_large"


def test_the_search_photo_is_not_kept(db, catalog, client, files, monkeypatch):
    publish(db, catalog, picture(1))
    before = db.execute("SELECT count(*) FROM offer_images").fetchone()[0]

    def refuse(*args, **kwargs):
        raise AssertionError("a search wrote a temporary file")

    for name in ("mkstemp", "NamedTemporaryFile", "TemporaryFile", "SpooledTemporaryFile"):
        monkeypatch.setattr(tempfile, name, refuse)
    # Big enough that an upload library would have spooled it to disk.
    big = encoded(picture(1, (900, 900)), "PNG", compress_level=0)
    assert len(big) > 1024 * 1024

    assert post_photo(client, big).status_code == 200

    assert not files.exists()
    assert db.execute("SELECT count(*) FROM offer_images").fetchone()[0] == before
    row = db.execute(
        "SELECT kind, query_text, best_tier, results_count, counted, user_id "
        "FROM searches"
    ).fetchall()
    assert row == [("photo", None, 1, 1, False, None)]


def test_nothing_found_is_logged_with_tier_five(db, client):
    body = post_photo(client, picture(1)).json()

    assert body == {
        "best_tier": 5, "category": None, "only_old": False, "offers_count": 0,
        "groups": [], "more_offers": 0, "similar_hidden": 0, "cheapest_first": True,
        "counted": False, "usage": None,
    }
    assert db.execute("SELECT best_tier FROM searches").fetchall() == [(5,)]


def test_the_category_fills_an_empty_page(db, catalog, client, engine):
    channel = catalog.channel()
    db.execute(
        "UPDATE channels SET category_id = "
        "(SELECT id FROM categories WHERE slug = 'beauty') WHERE id = %s",
        (channel,),
    )
    offer = publish(db, catalog, picture(1), channel=channel)
    engine.guesser.answer = "beauty"

    body = post_photo(client, picture(7)).json()

    assert (body["best_tier"], body["category"]) == (4, "beauty")
    assert body["groups"][0]["offers"][0]["id"] == offer


def test_without_weights_photo_search_says_so(client, monkeypatch):
    del app.dependency_overrides[api.photo_engine]
    monkeypatch.setattr(api, "_engine", None)
    monkeypatch.delenv("CLIP_WEIGHTS", raising=False)

    response = post_photo(client, picture(1))

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "photo_search_unavailable"


def test_an_offer_page_compares_wholesalers(db, catalog, client):
    mine = publish(db, catalog, picture(1), price=500)
    cheaper = publish(db, catalog, picture(1), price=300)
    publish(db, catalog, picture(1), price=100, days_old=45)  # old, newer exist

    body = client.get(f"/offers/{mine}").json()

    assert body["offer"]["id"] == mine
    assert [offer["id"] for offer in body["other_offers"]] == [cheaper]


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE offers SET status = 'hidden'",
        "UPDATE channels SET status = 'removed'",
        "UPDATE offers SET posted_at = now() - interval '61 days'",
    ],
    ids=["hidden", "channel removed", "too old"],
)
def test_what_is_not_visible_is_not_served(db, catalog, client, files, change):
    offer = publish(db, catalog, picture(1))
    url = client.get(f"/offers/{offer}").json()["offer"]["image_url"]
    path = files.joinpath(*url.removeprefix("/images/").split("/"))
    path.parent.mkdir(parents=True)
    path.write_bytes(encoded(picture(1)))
    assert client.get(url).content == encoded(picture(1))

    db.execute(change)

    assert client.get(f"/offers/{offer}").status_code == 404
    assert client.get(url).status_code == 404


@pytest.mark.parametrize("offer_id", ["999999", "0", "-1", str(2**70)])
def test_unknown_offers(client, offer_id):
    assert client.get(f"/offers/{offer_id}").status_code == 404


@pytest.mark.parametrize(
    "key",
    ["..%2F..%2F.env", "1/ab/../../../.env", "1/ab/" + "a" * 64 + ".jpg", "x"],
)
def test_other_files_cannot_be_read(client, key):
    assert client.get(f"/images/{key}").status_code == 404
