"""Safe photo loading and perceptual hash. Everything happens in memory.

Pillow and ImageHash (the "ml" extra) are imported inside the functions, so the
rest of the package works without them.
"""

import io
import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL import Image

MAX_FILE_BYTES = 10 * 1024 * 1024
# Same ceiling as the collector. Checked on the header, before decoding.
MAX_PIXELS = 50_000_000
MAX_SIDE = 1024
MIN_CROP_SIDE = 16
# MPO is a phone JPEG that carries a second picture; the first one is used.
ALLOWED_FORMATS = ("JPEG", "PNG", "WEBP")
# A grey-level spread below this means a blank or flat picture, whose pHash
# would "match" every other blank picture.
MIN_PHASH_CONTRAST = 4.0
_EXIF_ORIENTATION = 0x0112


class ImageError(ValueError):
    """The bytes are not a photo we accept, or the crop box is invalid."""


class CropError(ImageError):
    """The photo is fine, the crop box is not."""


@dataclass(frozen=True)
class CropBox:
    """Part of the photo to search, as fractions of the upright picture.

    (0, 0) is the top left corner after EXIF rotation, so the client does not
    need to know the pixel size of the file it sends.
    """

    left: float
    top: float
    width: float
    height: float

    def __post_init__(self) -> None:
        values = (self.left, self.top, self.width, self.height)
        if not all(math.isfinite(value) for value in values):
            raise CropError("crop box values must be finite numbers")
        # A small tolerance absorbs the rounding of the client.
        if (
            self.left < 0
            or self.top < 0
            or self.width <= 0
            or self.height <= 0
            or self.left + self.width > 1.001
            or self.top + self.height > 1.001
        ):
            raise CropError(f"crop box outside the picture: {values}")


def load_image(
    data: bytes, crop: CropBox | None = None, max_side: int = MAX_SIDE
) -> "Image.Image":
    """Decode, rotate upright, crop, convert to RGB and shrink to ``max_side``.

    The picture is never enlarged. Raises ImageError for anything unacceptable.
    """
    from PIL import Image, ImageOps

    if not data:
        raise ImageError("empty file")
    if len(data) > MAX_FILE_BYTES:
        raise ImageError(f"file larger than {MAX_FILE_BYTES} bytes")
    try:
        image = Image.open(io.BytesIO(data), formats=ALLOWED_FORMATS)
        width, height = image.size
        if width <= 0 or height <= 0 or width * height > MAX_PIXELS:
            raise ImageError(f"unreasonable dimensions: {width}x{height}")
        orientation = _orientation(image)
        if image.format in ("JPEG", "MPO"):
            _draft(image, crop, orientation, max_side)
        image.load()
        if orientation != 1:
            image = _upright(image, ImageOps)
        if crop is not None:
            image = _crop(image, crop)
        image = _to_rgb(image, Image)
        if max(image.size) > max_side:
            image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    except ImageError:
        raise
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise ImageError(f"unreadable photo: {type(error).__name__}") from error
    # No metadata (EXIF, GPS) travels further than this function.
    image.info.clear()
    return image


def _orientation(image: "Image.Image") -> int:
    try:
        return int(image.getexif().get(_EXIF_ORIENTATION, 1))
    except Exception:  # broken EXIF is common and never a reason to refuse
        return 1


def _upright(image: "Image.Image", image_ops) -> "Image.Image":
    try:
        return image_ops.exif_transpose(image)
    except Exception:
        return image


def _draft(image, crop: CropBox | None, orientation: int, max_side: int) -> None:
    """Let the JPEG decoder shrink big files early: less memory, less time."""
    width, height = image.size
    shown = (height, width) if orientation in (5, 6, 7, 8) else (width, height)
    part = (crop.width, crop.height) if crop else (1.0, 1.0)
    longest = max(shown[0] * part[0], shown[1] * part[1])
    if longest <= max_side:
        return
    scale = max_side / longest
    # draft() never goes below the requested size.
    image.draft("RGB", (math.ceil(width * scale), math.ceil(height * scale)))


def _crop(image: "Image.Image", crop: CropBox) -> "Image.Image":
    width, height = image.size
    left = round(crop.left * width)
    top = round(crop.top * height)
    right = min(width, round((crop.left + crop.width) * width))
    bottom = min(height, round((crop.top + crop.height) * height))
    if right - left < MIN_CROP_SIDE or bottom - top < MIN_CROP_SIDE:
        raise CropError(f"crop smaller than {MIN_CROP_SIDE} pixels")
    return image.crop((left, top, right, bottom))


def _to_rgb(image: "Image.Image", image_module) -> "Image.Image":
    """RGB, with transparent areas painted white."""
    if image.mode == "RGB":
        return image
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        background = image_module.new("RGBA", rgba.size, (255, 255, 255, 255))
        return image_module.alpha_composite(background, rgba).convert("RGB")
    return image.convert("RGB")


def phash_bits(image: "Image.Image") -> str | None:
    """64-bit perceptual hash as '0'/'1' text (PostgreSQL bit(64)).

    None for a flat picture: its hash carries no information.
    """
    import imagehash
    from PIL import ImageStat

    grey = image.convert("L").resize((32, 32))
    if ImageStat.Stat(grey).stddev[0] < MIN_PHASH_CONTRAST:
        return None
    bits = imagehash.phash(image, hash_size=8).hash.flatten()
    return "".join("1" if bit else "0" for bit in bits)


def hamming(first: str, second: str) -> int:
    if len(first) != len(second):
        raise ValueError("hashes of different lengths")
    return sum(a != b for a, b in zip(first, second))
