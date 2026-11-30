"""Delete what was collected more than 60 days ago (docs/decisions/0005, P60).

    python -m lguitou_ingest.retention --dry-run

Goes with a post: its offers, photo rows, photo files, hashes and embeddings.
The age counts from the last publication. Search results never show anything
older, so nothing visible disappears. Only counts are printed.

The collector runs this before every read.
"""

import argparse
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg

from lguitou_ingest import db
from lguitou_ingest.storage import LocalStorage, Storage

# Same window as the collector and the search (offers older are never shown).
MAX_AGE = timedelta(days=60)
REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Retention:
    posts: int = 0
    offers: int = 0
    photos: int = 0
    # CLIP and text vectors that go with these rows.
    embeddings: int = 0
    files: int = 0
    # Product groups left without any offer.
    products_deleted: int = 0
    # Product groups that keep offers: their centroid is emptied.
    products_reset: int = 0
    # Files that could not be deleted. Their posts stay for the next run.
    failures: tuple[str, ...] = ()

    def summary(self) -> str:
        return (
            f"posts={self.posts} offers={self.offers} photos={self.photos} "
            f"embeddings={self.embeddings} files={self.files} "
            f"products_deleted={self.products_deleted} "
            f"products_reset={self.products_reset} failed={len(self.failures)}"
        )


_OLD_POSTS = """
    SELECT p.id FROM raw_posts p
    WHERE p.posted_at < %(cutoff)s
        AND NOT EXISTS (
            SELECT 1 FROM offers o
            WHERE o.raw_post_id = p.id AND o.posted_at >= %(cutoff)s
        )
    ORDER BY p.id
    FOR UPDATE
"""

# Files of these posts that no other post points to, with the posts that use them.
_ORPHANED_FILES = """
    SELECT i.storage_key, array_agg(DISTINCT i.raw_post_id)
    FROM offer_images i
    WHERE i.raw_post_id = ANY (%(posts)s) AND i.storage_key IS NOT NULL
        AND NOT EXISTS (
            SELECT 1 FROM offer_images k
            WHERE k.storage_key = i.storage_key
                AND k.raw_post_id <> ALL (%(posts)s)
        )
    GROUP BY i.storage_key
    ORDER BY i.storage_key
"""

_COUNTS = """
    SELECT
        (SELECT count(*) FROM offers WHERE raw_post_id = ANY (%(posts)s)),
        (SELECT count(*) FROM offer_images WHERE raw_post_id = ANY (%(posts)s)),
        (SELECT count(clip_emb) FROM offer_images WHERE raw_post_id = ANY (%(posts)s))
        + (SELECT count(text_emb) FROM offers WHERE raw_post_id = ANY (%(posts)s))
"""

# Products that lose at least one offer, and whether any other offer stays.
_PRODUCTS = """
    SELECT product_id, bool_or(raw_post_id <> ALL (%(posts)s))
    FROM offers
    WHERE product_id IN (
        SELECT product_id FROM offers
        WHERE raw_post_id = ANY (%(posts)s) AND product_id IS NOT NULL
    )
    GROUP BY product_id
"""


def purge_old_posts(
    conn: psycopg.Connection,
    storage: Storage,
    *,
    now: datetime | None = None,
    dry_run: bool = False,
) -> Retention:
    """Delete posts older than ``MAX_AGE``. ``dry_run`` only counts.

    Files are deleted before the rows are committed: after an interruption the
    rows are still there and the next run finishes the job. The caller holds the
    collector lock, so no photo is being written meanwhile. ``now`` is for tests.
    """
    cutoff = (now or datetime.now(timezone.utc)) - MAX_AGE
    with conn.transaction():
        posts = [row[0] for row in conn.execute(_OLD_POSTS, {"cutoff": cutoff})]
        if not posts:
            return Retention()
        files = conn.execute(_ORPHANED_FILES, {"posts": posts}).fetchall()

        failures: list[str] = []
        deleted_files = len(files)
        if not dry_run:
            deleted_files = 0
            blocked: set[int] = set()
            for key, users in files:
                try:
                    storage.delete(key)
                except (OSError, ValueError) as error:
                    failures.append(f"{key}: {type(error).__name__}")
                    blocked.update(users)
                else:
                    deleted_files += 1
            posts = [post for post in posts if post not in blocked]

        values = {"posts": posts}
        offers, photos, embeddings = conn.execute(_COUNTS, values).fetchone()
        products = conn.execute(_PRODUCTS, values).fetchall()
        emptied = [product for product, stays in products if not stays]
        reduced = [product for product, stays in products if stays]

        if not dry_run:
            conn.execute("DELETE FROM raw_posts WHERE id = ANY (%(posts)s)", values)
            conn.execute("DELETE FROM products WHERE id = ANY (%s)", (emptied,))
            # A centroid is a mean of photo vectors, deleted ones included.
            conn.execute(
                "UPDATE products SET centroid = NULL, updated_at = now() "
                "WHERE id = ANY (%s)",
                (reduced,),
            )
    return Retention(
        posts=len(posts),
        offers=offers,
        photos=photos,
        embeddings=embeddings,
        files=deleted_files,
        products_deleted=len(emptied),
        products_reset=len(reduced),
        failures=tuple(failures),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m lguitou_ingest.retention")
    parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "data")
    parser.add_argument("--dry-run", action="store_true", help="count only")
    args = parser.parse_args(argv)

    try:
        from lguitou_api import config

        url = config.database_url()
        with psycopg.connect(url, autocommit=True, connect_timeout=10) as conn:
            if not db.try_run_lock(conn):
                print("retention: a collector run is in progress", file=sys.stderr)
                return 1
            result = purge_old_posts(
                conn, LocalStorage(args.data_dir / "images"), dry_run=args.dry_run
            )
    except (ImportError, psycopg.Error, OSError, RuntimeError, ValueError) as error:
        print(f"retention: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    print(f"retention: {result.summary()}{' (dry-run)' if args.dry_run else ''}")
    for failure in result.failures:
        print(f"retention: not deleted {failure}", file=sys.stderr)
    return 1 if result.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
