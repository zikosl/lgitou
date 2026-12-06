"""Delete what was collected more than 60 days ago (docs/decisions/0005, P60).

    python -m lguitou_ingest.retention --dry-run

Goes with a post: its offers, photo rows, photo files, hashes and embeddings.
The age counts from the last publication. Search results never show anything
older, so nothing visible disappears. Only counts are printed.

Posts go in batches, each in its own transaction: a long backlog never holds one
huge transaction, and what is done stays done after an interruption.

The collector runs this before every read.
"""

import argparse
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg

from lguitou_ingest import db
from lguitou_ingest.storage import Storage, storage_from_env

# Same window as the collector and the search (offers older are never shown).
MAX_AGE = timedelta(days=60)
# Posts deleted in one transaction.
BATCH = 200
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
    WHERE p.id > %(after)s AND p.posted_at < %(cutoff)s
        AND NOT EXISTS (
            SELECT 1 FROM offers o
            WHERE o.raw_post_id = p.id AND o.posted_at >= %(cutoff)s
        )
    ORDER BY p.id
    LIMIT %(batch)s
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
    batch: int = BATCH,
) -> Retention:
    """Delete posts older than ``MAX_AGE``. ``dry_run`` only counts.

    ``conn`` autocommits. Files are deleted before their rows are committed: after
    an interruption the rows are still there and the next run finishes the job.
    The caller holds the collector lock, so no photo is being written meanwhile.
    ``now`` is for tests.
    """
    cutoff = (now or datetime.now(timezone.utc)) - MAX_AGE
    # Counting changes nothing between two batches: it needs them all at once to
    # see which files and products would be left without a post.
    limit = None if dry_run else batch
    totals = dict.fromkeys(("posts", "offers", "photos", "embeddings", "files"), 0)
    deleted: set[int] = set()
    reset: set[int] = set()
    failures: list[str] = []
    after = 0
    while True:
        with conn.transaction():
            values = {"cutoff": cutoff, "after": after, "batch": limit}
            posts = [row[0] for row in conn.execute(_OLD_POSTS, values)]
            if not posts:
                break
            # A post kept because of its file is not selected again in this run.
            after = posts[-1]
            files = conn.execute(_ORPHANED_FILES, {"posts": posts}).fetchall()

            if dry_run:
                totals["files"] += len(files)
            else:
                blocked: set[int] = set()
                for key, users in files:
                    try:
                        storage.delete(key)
                    except (OSError, ValueError) as error:
                        failures.append(f"{key}: {type(error).__name__}")
                        blocked.update(users)
                    else:
                        totals["files"] += 1
                posts = [post for post in posts if post not in blocked]

            values = {"posts": posts}
            counts = conn.execute(_COUNTS, values).fetchone()
            for name, count in zip(("offers", "photos", "embeddings"), counts):
                totals[name] += count
            totals["posts"] += len(posts)
            products = conn.execute(_PRODUCTS, values).fetchall()
            emptied = [product for product, stays in products if not stays]
            reduced = [product for product, stays in products if stays]
            deleted.update(emptied)
            reset.update(reduced)

            if not dry_run:
                conn.execute("DELETE FROM raw_posts WHERE id = ANY (%(posts)s)", values)
                conn.execute("DELETE FROM products WHERE id = ANY (%s)", (emptied,))
                # A centroid is a mean of photo vectors, deleted ones included.
                conn.execute(
                    "UPDATE products SET centroid = NULL, updated_at = now() "
                    "WHERE id = ANY (%s)",
                    (reduced,),
                )
        if dry_run:
            break
    return Retention(
        **totals,
        products_deleted=len(deleted),
        # Emptied by a later batch: counted as deleted only.
        products_reset=len(reset - deleted),
        failures=tuple(failures),
    )


# What is kept about people, and for how long (docs/decisions/0009).
_ACCOUNT_DATA = (
    ("searches", "created_at < %(now)s - interval '365 days'"),
    # Codes live ten minutes; a day is kept for the limits of the hour.
    ("otp_codes", "created_at < %(now)s - interval '1 day'"),
    (
        "sessions",
        "expires_at < %(now)s - interval '1 day' "
        "OR revoked_at < %(now)s - interval '1 day'",
    ),
    ("trial_claims", "claimed_at < %(now)s - interval '90 days'"),
    # Product events: no personal data, but tied to a user until deleted.
    ("events", "created_at < %(now)s - make_interval(days => %(events_days)s)"),
)

EVENTS_DAYS_DEFAULT = 90


def events_days() -> int:
    """EVENTS_RETENTION_DAYS from the environment; a bad value gives the default."""
    try:
        days = int(os.environ.get("EVENTS_RETENTION_DAYS", ""))
    except ValueError:
        return EVENTS_DAYS_DEFAULT
    return days if days >= 1 else EVENTS_DAYS_DEFAULT


def purge_account_data(
    conn: psycopg.Connection,
    *,
    now: datetime | None = None,
    dry_run: bool = False,
) -> dict[str, int]:
    """Delete expired rows about people. Return how many per table."""
    values = {"now": now or datetime.now(timezone.utc), "events_days": events_days()}
    done = {}
    for table, expired in _ACCOUNT_DATA:
        if dry_run:
            query = f"SELECT count(*) FROM {table} WHERE {expired}"
            done[table] = conn.execute(query, values).fetchone()[0]
        else:
            done[table] = conn.execute(
                f"DELETE FROM {table} WHERE {expired}", values
            ).rowcount
    return done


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
                conn, storage_from_env(args.data_dir / "images"), dry_run=args.dry_run
            )
            people = purge_account_data(conn, dry_run=args.dry_run)
    except (ImportError, psycopg.Error, OSError, RuntimeError, ValueError) as error:
        print(f"retention: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    suffix = " (dry-run)" if args.dry_run else ""
    print(f"retention: {result.summary()}{suffix}")
    counts = " ".join(f"{table}={count}" for table, count in people.items())
    print(f"retention: accounts {counts}{suffix}")
    for failure in result.failures:
        print(f"retention: not deleted {failure}", file=sys.stderr)
    return 1 if result.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
