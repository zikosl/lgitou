"""Closest offer photos of a search photo: pHash and CLIP vector (HNSW).

The search photo is only passed as a hash and a vector. Nothing is written.
``as_of`` replaces the present time, to evaluate a frozen copy of the index.
"""

from dataclasses import dataclass
from datetime import datetime

import psycopg

from lguitou_api.search import settings
from lguitou_api.search.vectors import to_pgvector


@dataclass(frozen=True)
class ImageHit:
    image_id: int
    offer_id: int
    # Cosine similarity of the CLIP vectors.
    similarity: float
    # Hamming distance of the pHashes, None when one of the two has no hash.
    phash_distance: int | None


# Only offers a user may see. Age counts from the last publication.
_VISIBLE = """
    FROM offer_images i
    JOIN offers o ON o.id = i.offer_id
    JOIN channels c ON c.id = o.channel_id
    WHERE o.status = 'active'
        AND c.status = ANY (%(statuses)s)
        AND o.posted_at
            > coalesce(%(as_of)s::timestamptz, now()) - make_interval(days => %(max_age)s)
        AND i.clip_emb IS NOT NULL
"""

_COLUMNS = """
    i.id, o.id,
    1 - (i.clip_emb <=> %(vector)s::halfvec) AS similarity,
    bit_count(i.phash # %(phash)s::bit(64))::int AS distance
"""

_BY_VECTOR = f"""
    SELECT {_COLUMNS} {_VISIBLE}
    ORDER BY i.clip_emb <=> %(vector)s::halfvec
    LIMIT %(limit)s
"""

_BY_HASH = f"""
    SELECT {_COLUMNS} {_VISIBLE}
        AND bit_count(i.phash # %(phash)s::bit(64)) <= %(distance)s
    ORDER BY distance, similarity DESC, i.id
    LIMIT %(limit)s
"""


def nearest_images(
    conn: psycopg.Connection,
    vector: list[float],
    phash: str | None,
    *,
    limit: int = settings.PHOTO_TOP_IMAGES,
    max_distance: int = settings.DEFAULT_THRESHOLDS.phash_max_distance,
    as_of: datetime | None = None,
) -> list[ImageHit]:
    """The ``limit`` closest photos by vector, plus every near-identical pHash.

    Sorted by similarity, best first.
    """
    values = {
        "vector": to_pgvector(vector),
        "phash": phash,
        "statuses": list(settings.VISIBLE_CHANNEL_STATUSES),
        "max_age": settings.MAX_AGE_DAYS,
        "distance": max_distance,
        "as_of": as_of,
    }
    with conn.transaction():
        # Local to this transaction. The iterative scan keeps filling the result
        # when the filters drop rows the index returned.
        conn.execute(
            "SELECT set_config('hnsw.ef_search', %s, true), "
            "set_config('hnsw.max_scan_tuples', %s, true), "
            "set_config('hnsw.iterative_scan', 'relaxed_order', true)",
            (str(settings.HNSW_EF_SEARCH), str(settings.HNSW_MAX_SCAN_TUPLES)),
        )
        rows = conn.execute(_BY_VECTOR, {**values, "limit": limit}).fetchall()
        if phash is not None:
            rows += conn.execute(
                _BY_HASH, {**values, "limit": settings.PHOTO_PHASH_MATCHES}
            ).fetchall()
    hits = {row[0]: ImageHit(*row) for row in rows}
    return sorted(hits.values(), key=lambda hit: (-hit.similarity, hit.image_id))
