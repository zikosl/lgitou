"""Synthetic pictures, a fake embedder and catalog rows for the search tests."""

import hashlib
import io
import random

from PIL import Image

from lguitou_api.search.vectors import normalize_l2


def picture(seed: int, size=(96, 96)) -> Image.Image:
    """A grid of coloured blocks. The same seed gives the same picture."""
    rng = random.Random(seed)
    small = Image.new("RGB", (6, 6))
    small.putdata(
        [tuple(rng.randrange(256) for _ in range(3)) for _ in range(36)]
    )
    return small.resize(size, Image.Resampling.NEAREST)


def encoded(image: Image.Image, form: str = "PNG", **options) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, form, **options)
    return buffer.getvalue()


class FakeEmbedder:
    """Vector made of the pixels: close pictures give close vectors.

    Not a model. It only exercises the code around the real one.
    """

    def __init__(self):
        self.batches = []
        self.on_embed = None

    def embed(self, images):
        self.batches.append(len(images))
        if self.on_embed:
            self.on_embed()
        return [self.vector(image) for image in images]

    @staticmethod
    def vector(image) -> list[float]:
        pixels = image.convert("RGB").resize((16, 10), Image.Resampling.BILINEAR)
        values = [float(part) for part in pixels.tobytes()]
        mean = sum(values) / len(values)
        # 480 values, padded to 512; the last one keeps a flat picture non-zero.
        return normalize_l2([v - mean for v in values] + [0.0] * 31 + [0.001])


class Catalog:
    """Insert channels, posts, offers and photos in a test database."""

    def __init__(self, conn):
        self.conn = conn
        self.files: dict[str, bytes] = {}
        self._channels = 0
        self._messages = 0

    def read(self, key: str) -> bytes:
        try:
            return self.files[key]
        except KeyError:
            raise FileNotFoundError(key) from None

    def channel(self, *, status="active", consent=True) -> int:
        self._channels += 1
        return self.conn.execute(
            "INSERT INTO channels (username, status, ai_consent_at, ai_consent_ref) "
            # Agreed long ago: the posts of the tests are published after it.
            "VALUES (%s, %s, CASE WHEN %s THEN now() - interval '90 days' END, "
            "CASE WHEN %s THEN 'synthetic' END) RETURNING id",
            (f"canal_test_{self._channels}", status, consent, consent),
        ).fetchone()[0]

    def post(self, channel: int, *, days_old: float = 1, body: str | None = None) -> int:
        self._messages += 1
        return self.conn.execute(
            "INSERT INTO raw_posts (channel_id, tg_message_id, body, posted_at, "
            "content_hash) VALUES (%s, %s, %s, now() - make_interval(secs => %s), %s) "
            "RETURNING id",
            (channel, self._messages, body, days_old * 86_400, "0" * 64),
        ).fetchone()[0]

    def offer(self, post: int, *, status="active", title: str | None = None) -> int:
        return self.conn.execute(
            "INSERT INTO offers (raw_post_id, channel_id, title, status, posted_at) "
            "SELECT id, channel_id, %s, %s, posted_at FROM raw_posts WHERE id = %s "
            "RETURNING id",
            (title, status, post),
        ).fetchone()[0]

    def photo(self, post: int, data: bytes | None, *, offer: int | None = None,
              number: int = 0) -> int:
        """``data=None``: a row whose file is missing."""
        digest = hashlib.sha256(data or f"{post}/{number}".encode()).hexdigest()
        key = f"1/{digest[:2]}/{digest}.png"
        if data is not None:
            self.files[key] = data
        return self.conn.execute(
            "INSERT INTO offer_images (raw_post_id, offer_id, image_no, "
            "tg_message_id, storage_key, content_sha256) "
            "VALUES (%s, %s, %s, 1, %s, %s) RETURNING id",
            (post, offer, number, key, digest),
        ).fetchone()[0]
