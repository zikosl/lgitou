"""Identify a downloaded photo from its first bytes, without decoding it."""

from dataclasses import dataclass

MAX_PIXELS = 50_000_000

# JPEG markers that start a frame and carry the dimensions.
_JPEG_FRAMES = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
_JPEG_STANDALONE = frozenset({0x01, *range(0xD0, 0xDA)})


class ImageError(ValueError):
    """Not a JPEG, PNG or WebP photo of a reasonable size."""


@dataclass(frozen=True)
class ImageInfo:
    extension: str
    width: int
    height: int


def _jpeg_size(data: bytes) -> tuple[int, int]:
    index = 2
    while index + 4 <= len(data):
        if data[index] != 0xFF:
            break
        marker = data[index + 1]
        if marker == 0xFF:
            index += 1
            continue
        if marker in _JPEG_STANDALONE:
            index += 2
            continue
        length = int.from_bytes(data[index + 2 : index + 4], "big")
        if length < 2:
            break
        if marker in _JPEG_FRAMES:
            if index + 9 > len(data):
                break
            height = int.from_bytes(data[index + 5 : index + 7], "big")
            width = int.from_bytes(data[index + 7 : index + 9], "big")
            return width, height
        index += 2 + length
    raise ImageError("JPEG without readable dimensions")


def _webp_size(data: bytes) -> tuple[int, int]:
    chunk = data[12:16]
    if len(data) >= 30:
        if chunk == b"VP8 " and data[23:26] == b"\x9d\x01\x2a":
            width = int.from_bytes(data[26:28], "little") & 0x3FFF
            height = int.from_bytes(data[28:30], "little") & 0x3FFF
            return width, height
        if chunk == b"VP8L" and data[20] == 0x2F:
            bits = int.from_bytes(data[21:25], "little")
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        if chunk == b"VP8X":
            width = int.from_bytes(data[24:27], "little") + 1
            height = int.from_bytes(data[27:30], "little") + 1
            return width, height
    raise ImageError("WebP without readable dimensions")


def inspect_image(data: bytes) -> ImageInfo:
    if data.startswith(b"\xff\xd8\xff"):
        extension, (width, height) = "jpg", _jpeg_size(data)
    elif data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16] == b"IHDR":
        extension = "png"
        width = int.from_bytes(data[16:20], "big")
        height = int.from_bytes(data[20:24], "big")
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        extension, (width, height) = "webp", _webp_size(data)
    else:
        raise ImageError("not a JPEG, PNG or WebP file")
    if width <= 0 or height <= 0 or width * height > MAX_PIXELS:
        raise ImageError(f"unreasonable dimensions: {width}x{height}")
    return ImageInfo(extension, width, height)
