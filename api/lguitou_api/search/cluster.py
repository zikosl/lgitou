"""Group the offers that show the same product.

    python -m lguitou_api.search.cluster

An offer with at least one indexed photo joins an existing product when one of
its photos has nearly the same pHash as a photo of that product, or is close
enough to the product's centroid. Otherwise it opens a new product. The centroid
is the mean of the photo vectors of the product.

Only photos already indexed are used, so the consent rule of the indexer applies.
Thresholds are uncalibrated starting points (settings.py).
"""

from dataclasses import dataclass

import psycopg

from lguitou_api.config import database_url
from lguitou_api.search import settings

# Two runs at the same time would open the same product twice.
LOCK_KEY = 4_917_302_208_447_211_091


@dataclass(frozen=True)
class ClusterResult:
    joined: int = 0
    created: int = 0
    # Centroids that had been emptied and were computed again.
    refreshed: int = 0
    # Products left without any offer.
    removed: int = 0


_REMOVE_EMPTY = """
    DELETE FROM products p
    WHERE NOT EXISTS (SELECT 1 FROM offers o WHERE o.product_id = p.id)
"""

# A product is named after one of its offers. When that offer left (purge, new
# reading, removed channel), the oldest remaining title takes its place.
_RETITLE = """
    UPDATE products p SET updated_at = now(), title = (
        SELECT o.title FROM offers o
        WHERE o.product_id = p.id AND o.title IS NOT NULL
        ORDER BY o.posted_at, o.id LIMIT 1
    )
    WHERE p.title IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM offers o WHERE o.product_id = p.id AND o.title = p.title
    )
"""

# The mean of unit vectors. Cosine distance ignores the length of the result.
_CENTROID = """
    UPDATE products p SET centroid = mean.value, updated_at = now()
    FROM (
        SELECT avg(i.clip_emb) AS value
        FROM offer_images i JOIN offers o ON o.id = i.offer_id
        WHERE o.product_id = %(product)s AND i.clip_emb IS NOT NULL
    ) AS mean
    WHERE p.id = %(product)s AND mean.value IS NOT NULL
"""

_STALE = """
    SELECT p.id FROM products p
    WHERE p.centroid IS NULL AND EXISTS (
        SELECT 1 FROM offers o JOIN offer_images i ON i.offer_id = o.id
        WHERE o.product_id = p.id AND i.clip_emb IS NOT NULL
    )
    ORDER BY p.id
"""

_PENDING = """
    SELECT o.id, o.category_id, o.title
    FROM offers o
    JOIN channels c ON c.id = o.channel_id
    WHERE o.product_id IS NULL AND o.status = 'active'
        AND c.status = ANY (%(statuses)s)
        AND o.posted_at > now() - make_interval(days => %(max_age)s)
        AND EXISTS (
            SELECT 1 FROM offer_images i
            WHERE i.offer_id = o.id AND i.clip_emb IS NOT NULL
        )
    ORDER BY o.posted_at, o.id
"""

# Two offers whose categories are both known and differ are never merged.
_SAME_CATEGORY = """
    (p.category_id IS NULL OR %(category)s::int IS NULL
        OR p.category_id = %(category)s::int)
"""

_BY_HASH = f"""
    SELECT p.id
    FROM offer_images mine
    JOIN offer_images theirs
        ON bit_count(mine.phash # theirs.phash) <= %(distance)s
    JOIN offers o ON o.id = theirs.offer_id
    JOIN products p ON p.id = o.product_id
    WHERE mine.offer_id = %(offer)s AND {_SAME_CATEGORY}
    ORDER BY bit_count(mine.phash # theirs.phash), p.id
    LIMIT 1
"""

# For each photo of the offer, the closest centroid (index scan), then the best.
_BY_CENTROID = f"""
    SELECT near.id, 1 - near.distance
    FROM offer_images mine
    CROSS JOIN LATERAL (
        SELECT p.id, p.centroid <=> mine.clip_emb AS distance
        FROM products p
        WHERE p.centroid IS NOT NULL AND {_SAME_CATEGORY}
        ORDER BY p.centroid <=> mine.clip_emb
        LIMIT 1
    ) AS near
    WHERE mine.offer_id = %(offer)s AND mine.clip_emb IS NOT NULL
    ORDER BY near.distance, near.id
    LIMIT 1
"""


def cluster_offers(
    conn: psycopg.Connection,
    thresholds: settings.Thresholds = settings.DEFAULT_THRESHOLDS,
) -> ClusterResult:
    """Give a product to every indexed offer that has none. ``conn`` autocommits."""
    removed = conn.execute(_REMOVE_EMPTY).rowcount
    conn.execute(_RETITLE)

    refreshed = 0
    for (product,) in conn.execute(_STALE).fetchall():
        refreshed += conn.execute(_CENTROID, {"product": product}).rowcount

    pending = conn.execute(
        _PENDING,
        {
            "statuses": list(settings.VISIBLE_CHANNEL_STATUSES),
            "max_age": settings.MAX_AGE_DAYS,
        },
    ).fetchall()
    joined = created = 0
    for offer, category, title in pending:
        with conn.transaction():
            values = {
                "offer": offer,
                "category": category,
                "distance": thresholds.phash_max_distance,
            }
            row = conn.execute(_BY_HASH, values).fetchone()
            product = row[0] if row else None
            if product is None:
                row = conn.execute(_BY_CENTROID, values).fetchone()
                if row and row[1] >= thresholds.cluster_join:
                    product = row[0]
            new = product is None
            if new:
                product = conn.execute(
                    "INSERT INTO products (category_id, title) VALUES (%s, %s) "
                    "RETURNING id",
                    (category, title),
                ).fetchone()[0]
            # The agreement may be withdrawn meanwhile: the offer is then gone.
            taken = conn.execute(
                "UPDATE offers SET product_id = %s, updated_at = now() "
                "WHERE id = %s AND product_id IS NULL",
                (product, offer),
            ).rowcount
            if not taken:
                if new:
                    conn.execute("DELETE FROM products WHERE id = %s", (product,))
                continue
            if not new:
                conn.execute(
                    "UPDATE products SET category_id = coalesce(category_id, %s), "
                    "title = coalesce(title, %s) WHERE id = %s",
                    (category, title, product),
                )
            conn.execute(_CENTROID, {"product": product})
        created += new
        joined += not new
    return ClusterResult(joined, created, refreshed, removed)


def main() -> int:
    with psycopg.connect(database_url(), autocommit=True) as conn:
        if not conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK_KEY,)).fetchone()[0]:
            print("cluster: another run is in progress")
            return 1
        result = cluster_offers(conn)
    print(
        f"cluster: joined={result.joined} created={result.created} "
        f"refreshed={result.refreshed} removed={result.removed}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
