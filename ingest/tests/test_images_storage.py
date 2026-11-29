import pytest

from lguitou_ingest.images import ImageError, ImageInfo, inspect_image
from lguitou_ingest.storage import LocalStorage, image_key

SHA = "ab" * 32


def test_png(make_png):
    assert inspect_image(make_png(8, 6)) == ImageInfo("png", 8, 6)


def test_jpeg():
    app0 = b"\xff\xe0\x00\x04ab"
    frame = b"\xff\xc0\x00\x11\x08" + (6).to_bytes(2, "big") + (8).to_bytes(2, "big")
    data = b"\xff\xd8" + app0 + frame + b"\x00" * 10 + b"\xff\xd9"

    assert inspect_image(data) == ImageInfo("jpg", 8, 6)


def test_webp():
    data = (
        b"RIFF\x16\x00\x00\x00WEBPVP8X\x0a\x00\x00\x00\x00\x00\x00\x00"
        + (7).to_bytes(3, "little")
        + (5).to_bytes(3, "little")
    )

    assert inspect_image(data) == ImageInfo("webp", 8, 6)


@pytest.mark.parametrize(
    "data",
    [b"", b"<html></html>", b"\xff\xd8\xff", b"RIFF\x00\x00\x00\x00WEBP", b"GIF89a"],
)
def test_other_files_are_refused(data):
    with pytest.raises(ImageError):
        inspect_image(data)


def test_huge_dimensions_are_refused(make_png):
    with pytest.raises(ImageError):
        inspect_image(make_png(100_000, 100_000))


def test_local_storage(tmp_path):
    storage = LocalStorage(tmp_path)
    key = image_key(7, SHA, "jpg")

    storage.put(key, b"data")
    storage.put(key, b"data")

    assert storage.exists(key)
    assert (tmp_path / "7" / "ab" / f"{SHA}.jpg").read_bytes() == b"data"
    assert list(tmp_path.rglob("*.part")) == []
    storage.delete(key)
    storage.delete(key)
    assert not storage.exists(key)


@pytest.mark.parametrize(
    "key",
    ["../outside.jpg", f"7/ab/../../{SHA}.jpg", f"/7/ab/{SHA}.jpg", f"7\\ab\\{SHA}.jpg"],
)
def test_keys_cannot_leave_the_folder(tmp_path, key):
    with pytest.raises(ValueError):
        LocalStorage(tmp_path).put(key, b"data")


def test_key_parts_are_validated():
    with pytest.raises(ValueError):
        image_key(7, SHA, "../exe")
