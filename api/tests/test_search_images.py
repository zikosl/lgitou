"""Photo loading, pHash, embedder. No database, no network, no weights."""

import hashlib

import pytest

pytest.importorskip("PIL")
pytest.importorskip("imagehash")

from PIL import Image  # noqa: E402
from search_helpers import encoded, picture  # noqa: E402

from lguitou_api.search import images, vectors  # noqa: E402
from lguitou_api.search.embed import (  # noqa: E402
    DEFAULT_MODEL,
    EmbedderUnavailable,
    checked_weights,
)
from lguitou_api.search.images import CropBox, ImageError, load_image  # noqa: E402


@pytest.mark.parametrize("form", ["PNG", "JPEG", "WEBP"])
def test_the_three_accepted_formats(form):
    loaded = load_image(encoded(picture(1), form))

    assert loaded.mode == "RGB" and loaded.size == (96, 96)


@pytest.mark.parametrize(
    "data", [b"", b"not a picture", b"%PDF-1.7", encoded(picture(1))[:40]]
)
def test_bad_files_are_refused(data):
    with pytest.raises(ImageError):
        load_image(data)


def test_a_gif_is_refused():
    with pytest.raises(ImageError):
        load_image(encoded(picture(1), "GIF"))


def test_too_big_files_and_pictures_are_refused(monkeypatch):
    data = encoded(picture(1))
    monkeypatch.setattr(images, "MAX_FILE_BYTES", len(data) - 1)
    with pytest.raises(ImageError, match="larger"):
        load_image(data)
    monkeypatch.setattr(images, "MAX_FILE_BYTES", len(data))
    monkeypatch.setattr(images, "MAX_PIXELS", 96 * 96 - 1)
    with pytest.raises(ImageError, match="dimensions"):
        load_image(data)


def test_large_pictures_shrink_and_small_ones_do_not_grow():
    big = load_image(encoded(picture(1, (3000, 1500)), "JPEG"))
    small = load_image(encoded(picture(1, (40, 20))))

    assert big.size == (1024, 512)
    assert small.size == (40, 20)


def test_transparency_becomes_white():
    clear = Image.new("RGBA", (32, 32), (255, 0, 0, 0))

    assert load_image(encoded(clear)).getpixel((0, 0)) == (255, 255, 255)


def _halves():
    """Left half red, right half blue."""
    image = Image.new("RGB", (100, 80), (255, 0, 0))
    image.paste((0, 0, 255), (50, 0, 100, 80))
    return image


def test_crop_uses_fractions_of_the_picture():
    cropped = load_image(encoded(_halves()), CropBox(0.5, 0.0, 0.5, 0.5))

    assert cropped.size == (50, 40)
    assert cropped.getpixel((0, 0)) == (0, 0, 255)


def test_crop_applies_to_the_upright_photo():
    exif = Image.Exif()
    exif[0x0112] = 6  # stored sideways: shown rotated by 90 degrees clockwise
    data = encoded(_halves(), "PNG", exif=exif)

    assert load_image(data).size == (80, 100)
    top = load_image(data, CropBox(0.0, 0.0, 1.0, 0.5))
    assert top.getpixel((10, 10)) == (255, 0, 0)
    assert not top.info


@pytest.mark.parametrize(
    "box",
    [
        (-0.1, 0, 0.5, 0.5),
        (0, 0, 0, 0.5),
        (0.6, 0, 0.5, 0.5),
        (0, 0, 0.5, 1.2),
        (float("nan"), 0, 0.5, 0.5),
        (0, 0, float("inf"), 0.5),
    ],
)
def test_a_crop_outside_the_picture_is_refused(box):
    with pytest.raises(ImageError):
        CropBox(*box)


def test_a_tiny_crop_is_refused():
    with pytest.raises(ImageError, match="smaller"):
        load_image(encoded(picture(1)), CropBox(0, 0, 0.1, 0.1))


def test_phash_survives_resizing_and_recompression():
    original = images.phash_bits(picture(1, (600, 600)))
    copy = images.phash_bits(
        load_image(encoded(picture(1, (600, 600)).resize((240, 240)), "JPEG", quality=60))
    )
    other = images.phash_bits(picture(2, (600, 600)))

    assert len(original) == 64 and set(original) <= {"0", "1"}
    assert images.hamming(original, copy) <= 8
    assert images.hamming(original, other) > 8


def test_a_flat_picture_has_no_phash():
    assert images.phash_bits(Image.new("RGB", (64, 64), (250, 250, 250))) is None


def test_vector_text_and_normalisation():
    unit = vectors.normalize_l2([3.0, 4.0] + [0.0] * 510)

    assert unit[:2] == [0.6, 0.8]
    assert vectors.to_pgvector(unit).startswith("[0.6,0.8,0,")
    for bad in ([1.0] * 511, [float("nan")] * 512):
        with pytest.raises(ValueError):
            vectors.to_pgvector(bad)
    with pytest.raises(ValueError):
        vectors.normalize_l2([0.0] * 512)


def _env(path, sha, **more):
    return {"CLIP_WEIGHTS": str(path), "CLIP_WEIGHTS_SHA256": sha, **more}


def test_weights_are_used_only_with_the_pinned_hash(tmp_path):
    weights = tmp_path / "model.bin"
    weights.write_bytes(b"synthetic weights")
    sha = hashlib.sha256(b"synthetic weights").hexdigest()

    assert checked_weights(_env(weights, sha.upper())) == (weights, DEFAULT_MODEL)
    assert checked_weights(_env(weights, sha, CLIP_MODEL="autre"))[1] == "autre"
    with pytest.raises(EmbedderUnavailable, match="mismatch"):
        checked_weights(_env(weights, "0" * 64))
    with pytest.raises(EmbedderUnavailable, match="not found"):
        checked_weights(_env(tmp_path / "absent.bin", sha))
    for incomplete in ({}, {"CLIP_WEIGHTS": str(weights)}, {"CLIP_WEIGHTS_SHA256": sha}):
        with pytest.raises(EmbedderUnavailable, match="set CLIP_WEIGHTS"):
            checked_weights(incomplete)


def test_the_real_architecture_gives_unit_vectors():
    """ViT-B/32 with RANDOM weights: shapes and batching, not relevance."""
    open_clip = pytest.importorskip("open_clip")
    from lguitou_api.search.embed import ClipEmbedder

    model, _, preprocess = open_clip.create_model_and_transforms(
        DEFAULT_MODEL, pretrained=None, device="cpu"
    )
    embedder = ClipEmbedder(model, preprocess)
    batch = [picture(seed) for seed in range(18)]

    together = embedder.embed(batch)
    alone = embedder.embed([batch[17]])[0]

    assert len(together) == 18
    assert all(len(vector) == 512 for vector in together)
    assert sum(value * value for value in together[0]) == pytest.approx(1.0)
    assert together[17] == pytest.approx(alone, abs=1e-5)

    texts = ClipEmbedder(
        model, preprocess, open_clip.get_tokenizer(DEFAULT_MODEL)
    ).embed_texts(["a product photo", "something else"])
    assert [len(vector) for vector in texts] == [512, 512]
    assert sum(value * value for value in texts[0]) == pytest.approx(1.0)
    with pytest.raises(EmbedderUnavailable, match="tokenizer"):
        embedder.embed_texts(["x"])
