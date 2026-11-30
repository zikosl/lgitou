"""Compute pHash and CLIP vector of collected photos.

    python -m lguitou_api.search.index

With LEGAL_GATE=on, only photos posted after the channel owner agreed in writing
are read (docs/decisions/0005). Off by default (0007). Counts are printed, never
contents.
"""

import argparse
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import psycopg

from lguitou_api.config import REPO_ROOT, database_url, legal_gate
from lguitou_api.search import settings
from lguitou_api.search.embed import BATCH_SIZE, Embedder, EmbedderUnavailable, load_clip
from lguitou_api.search.images import ImageError, load_image, phash_bits
from lguitou_api.search.vectors import to_pgvector

# The collector's storage keys: <channel>/<2 hex>/<sha256>.<type>
STORAGE_KEY = re.compile(r"[0-9]+/[0-9a-f]{2}/[0-9a-f]{64}\.(?:jpg|png|webp)")


# Runs that may fail on one photo before it is left alone.
MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class IndexResult:
    indexed: int = 0
    # Missing or unreadable file: tried again, up to MAX_ATTEMPTS runs.
    failed: int = 0
    # Of those, the photos that will not be tried again.
    given_up: int = 0


def local_reader(root: Path) -> Callable[[str], bytes]:
    def read(key: str) -> bytes:
        if not STORAGE_KEY.fullmatch(key):
            raise ValueError(f"invalid storage key: {key!r}")
        return Path(root, *key.split("/")).read_bytes()

    return read


_ALLOWED = """
    (NOT %(gate)s::boolean OR coalesce(p.posted_at >= c.ai_consent_at, false))
    AND c.status = ANY (%(statuses)s)
    AND p.posted_at > now() - make_interval(days => %(max_age)s)
"""

_PENDING = f"""
    SELECT i.id, i.storage_key, i.content_sha256
    FROM offer_images i
    JOIN raw_posts p ON p.id = i.raw_post_id
    JOIN channels c ON c.id = p.channel_id
    WHERE i.id > %(after)s AND i.storage_key IS NOT NULL AND i.clip_emb IS NULL
        AND i.embed_attempts < %(max_attempts)s
        AND {_ALLOWED}
    ORDER BY i.id
    LIMIT %(batch)s
"""

# Not counted against a file that replaced the one that failed.
_FAILED = """
    UPDATE offer_images SET embed_attempts = embed_attempts + 1
    WHERE id = %(id)s AND content_sha256 IS NOT DISTINCT FROM %(sha)s
    RETURNING embed_attempts
"""

# Checked again while writing: the photo may have been replaced, or the agreement
# withdrawn, while it was being computed.
_STORE = f"""
    UPDATE offer_images i
    SET phash = %(phash)s::bit(64), clip_emb = %(vector)s::vector
    FROM raw_posts p, channels c
    WHERE i.id = %(id)s AND i.content_sha256 IS NOT DISTINCT FROM %(sha)s
        AND p.id = i.raw_post_id AND c.id = p.channel_id AND {_ALLOWED}
"""


def index_images(
    conn: psycopg.Connection,
    read: Callable[[str], bytes],
    embedder: Embedder,
    *,
    limit: int | None = None,
    gate: bool = False,
) -> IndexResult:
    """Fill ``phash`` and ``clip_emb`` where they are empty. ``conn`` autocommits.

    ``gate``: read only what a written agreement covers (LEGAL_GATE).
    """
    allowed = {
        "gate": gate,
        "statuses": list(settings.VISIBLE_CHANNEL_STATUSES),
        "max_age": settings.MAX_AGE_DAYS,
    }
    indexed = failed = given_up = after = 0
    while limit is None or indexed + failed < limit:
        batch = BATCH_SIZE if limit is None else min(BATCH_SIZE, limit - indexed - failed)
        rows = conn.execute(
            _PENDING,
            {**allowed, "after": after, "batch": batch, "max_attempts": MAX_ATTEMPTS},
        ).fetchall()
        if not rows:
            break
        after = rows[-1][0]
        loaded = []
        for image_id, key, sha in rows:
            try:
                loaded.append((image_id, sha, load_image(read(key))))
            except (OSError, ImageError, ValueError):
                failed += 1
                row = conn.execute(_FAILED, {"id": image_id, "sha": sha}).fetchone()
                given_up += row is not None and row[0] >= MAX_ATTEMPTS
        if not loaded:
            continue
        vectors = embedder.embed([image for _, _, image in loaded])
        for (image_id, sha, image), vector in zip(loaded, vectors, strict=True):
            cursor = conn.execute(
                _STORE,
                {
                    **allowed,
                    "id": image_id,
                    "sha": sha,
                    "phash": phash_bits(image),
                    "vector": to_pgvector(vector),
                },
            )
            indexed += cursor.rowcount
    return IndexResult(indexed, failed, given_up)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m lguitou_api.search.index")
    parser.add_argument("--images-dir", type=Path, default=REPO_ROOT / "data" / "images")
    parser.add_argument("--limit", type=int, help="most photos to treat in this run")
    args = parser.parse_args(argv)

    try:
        gate = legal_gate()
        embedder = load_clip()
    except (EmbedderUnavailable, ValueError) as error:
        print(f"index: {error}", file=sys.stderr)
        return 1
    with psycopg.connect(database_url(), autocommit=True) as conn:
        result = index_images(
            conn, local_reader(args.images_dir), embedder, limit=args.limit, gate=gate
        )
    print(
        f"index: {result.indexed} photo(s) indexed, {result.failed} failed, "
        f"{result.given_up} given up"
    )
    return 1 if result.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
