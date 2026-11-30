"""The embedding process and its client, with a fake model (no weights)."""

import socket

import pytest

pytest.importorskip("PIL")
pytest.importorskip("imagehash")

from fastapi.testclient import TestClient  # noqa: E402
from search_helpers import FakeEmbedder, picture  # noqa: E402

from lguitou_api.search import embed, embed_server  # noqa: E402
from lguitou_api.search.category import CategoryGuesser  # noqa: E402
from lguitou_api.search.embed import (  # noqa: E402
    BATCH_SIZE,
    EmbedderUnavailable,
    RemoteEmbedder,
    load_embedder,
)

URL = "http://127.0.0.1:8001"


class Model(FakeEmbedder):
    name = "fake-model"

    def embed_texts(self, texts):
        return [self.vector(picture(len(text))) for text in texts]


@pytest.fixture
def model() -> Model:
    return Model()


@pytest.fixture
def http(model) -> TestClient:
    return TestClient(embed_server.create_app(model))


@pytest.fixture
def remote(http) -> RemoteEmbedder:
    def send(path, body, headers):
        if body is None:
            response = http.get(path, headers=headers)
        else:
            response = http.post(path, content=body, headers=headers)
        if response.status_code != 200:
            raise OSError(f"HTTP {response.status_code}")
        return response.content

    return RemoteEmbedder(URL, send)


def test_the_same_pixels_give_the_same_vectors(remote, model):
    pictures = [picture(n) for n in range(BATCH_SIZE + 2)]

    vectors = remote.embed(pictures)

    assert vectors == [pytest.approx(model.vector(p)) for p in pictures]
    assert model.batches == [BATCH_SIZE, 2]
    assert remote.name == "fake-model"


def test_no_picture_no_call(remote, model):
    assert remote.embed([]) == [] and model.batches == []


def test_the_category_guesser_gets_its_vectors_from_the_process(remote, model):
    texts = ["a", "bb"]

    assert remote.embed_texts(texts) == [
        pytest.approx(v) for v in model.embed_texts(texts)
    ]
    assert isinstance(CategoryGuesser.from_embedder(remote), CategoryGuesser)


@pytest.mark.parametrize(
    ("sizes", "body"),
    [
        ("", b""),
        ("2x2", b"x"),
        ("2x2", b"x" * 13),
        ("2x2,2x2", b"x" * 12),
        ("0x2", b""),
        ("2x2x2", b"x" * 12),
        ("100000x100000", b"x"),
        (",".join(["1x1"] * (BATCH_SIZE + 1)), b"x" * 3 * (BATCH_SIZE + 1)),
    ],
)
def test_bad_picture_requests_are_refused(http, model, sizes, body):
    response = http.post("/images", content=body, headers={"X-Sizes": sizes})

    assert response.status_code == 400 and model.batches == []


@pytest.mark.parametrize("texts", [[], ["x"] * 65, ["x" * 301]])
def test_bad_text_requests_are_refused(http, texts):
    assert http.post("/texts", json={"texts": texts}).status_code == 400


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com:8001",
        "https://127.0.0.1:8001",
        "http://127.0.0.1.example.com",
        "http://user@example.com@evil.test",
        "file:///etc/passwd",
        "127.0.0.1:8001",
    ],
)
def test_pictures_are_only_sent_to_this_machine(url):
    with pytest.raises(EmbedderUnavailable, match="EMBED_URL"):
        RemoteEmbedder(url, lambda *a: pytest.fail("nothing may be sent"))


@pytest.mark.parametrize(
    "answer",
    [b"not json", b"[]", b'{"dim": 768}'],
    ids=["text", "list", "other model"],
)
def test_an_unexpected_process_is_refused(answer):
    with pytest.raises(EmbedderUnavailable):
        RemoteEmbedder(URL, lambda *a: answer)


def test_wrong_vectors_are_refused():
    def send(path, body, headers):
        return b'{"dim": 512}' if path == "/info" else b'{"vectors": [[1.0]]}'

    with pytest.raises(EmbedderUnavailable, match="vectors"):
        RemoteEmbedder(URL, send).embed([picture(1)])


def test_a_stopped_process_makes_the_embedder_unavailable():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    with pytest.raises(EmbedderUnavailable):
        load_embedder({"EMBED_URL": f"http://127.0.0.1:{port}"})


def test_without_the_address_the_model_is_loaded_here(monkeypatch):
    monkeypatch.setattr(embed, "load_clip", lambda environ: "in this process")

    assert load_embedder({"EMBED_URL": " "}) == "in this process"
