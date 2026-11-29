"""SQL of the collector. Schema: api/lguitou_api/db/migrations
(0002_catalog.sql, 0005_collector_resume.sql).

Connections must be in autocommit mode; transactions are opened explicitly.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

import psycopg

from lguitou_ingest.parser import Photo, Post

# Arbitrary constant: only one collector run at a time, so pacing holds.
RUN_LOCK_KEY = 7_140_265_002
MAX_ERROR = 500


@dataclass(frozen=True)
class Channel:
    id: int
    username: str
    last_message_id: int
    # Set while the first read of the channel is unfinished.
    backfill_before: int | None = None


@dataclass(frozen=True)
class RetryPost:
    """A stored post with a photo that is still worth trying."""

    message_id: int
    # Highest message id of the post: differs from message_id for an album.
    last_message_id: int


@dataclass(frozen=True)
class ExistingPost:
    id: int
    content_hash: str


@dataclass(frozen=True)
class ImageRow:
    tg_message_id: int
    source_url: str | None
    storage_key: str | None
    content_sha256: str | None
    download_attempts: int = 0


@dataclass(frozen=True)
class StoredImage:
    storage_key: str
    content_sha256: str
    width: int
    height: int


@dataclass(frozen=True)
class SaveResult:
    # "new", "updated" or "unchanged"
    outcome: str
    # Files that a row stopped pointing to.
    stale_keys: tuple[str, ...]


def try_run_lock(conn: psycopg.Connection) -> bool:
    """Held until the connection closes."""
    return conn.execute(
        "SELECT pg_try_advisory_lock(%s)", (RUN_LOCK_KEY,)
    ).fetchone()[0]


def register_channel(conn: psycopg.Connection, username: str) -> str:
    """Add a channel as active, or activate a pending one. Return its status.

    'paused' and 'removed' channels are left as they are.
    """
    conn.execute(
        "INSERT INTO channels (username, status) VALUES (%s, 'active') "
        "ON CONFLICT (username) DO UPDATE SET status = 'active' "
        "WHERE channels.status = 'pending'",
        (username,),
    )
    return conn.execute(
        "SELECT status FROM channels WHERE username = %s", (username,)
    ).fetchone()[0]


def active_channels(
    conn: psycopg.Connection, usernames: list[str] | None, limit: int
) -> list[Channel]:
    """Active channels, the longest unread first."""
    query = (
        "SELECT id, username, last_message_id, backfill_before FROM channels "
        "WHERE status = 'active'"
    )
    params: list = []
    if usernames:
        query += " AND username = ANY (%s)"
        params.append(usernames)
    query += " ORDER BY last_polled_at NULLS FIRST, id LIMIT %s"
    params.append(limit)
    return [Channel(*row) for row in conn.execute(query, params).fetchall()]


def channel_status(conn: psycopg.Connection, channel_id: int) -> str | None:
    row = conn.execute(
        "SELECT status FROM channels WHERE id = %s", (channel_id,)
    ).fetchone()
    return row[0] if row else None


def find_post(
    conn: psycopg.Connection, channel_id: int, message_id: int
) -> ExistingPost | None:
    row = conn.execute(
        "SELECT id, content_hash FROM raw_posts "
        "WHERE channel_id = %s AND tg_message_id = %s",
        (channel_id, message_id),
    ).fetchone()
    return ExistingPost(*row) if row else None


def post_images(conn: psycopg.Connection, post_id: int) -> dict[int, ImageRow]:
    rows = conn.execute(
        "SELECT image_no, tg_message_id, source_url, storage_key, content_sha256, "
        "download_attempts FROM offer_images WHERE raw_post_id = %s",
        (post_id,),
    ).fetchall()
    return {row[0]: ImageRow(*row[1:]) for row in rows}


def _upsert_post(
    conn: psycopg.Connection, channel_id: int, post: Post
) -> tuple[int, str]:
    row = conn.execute(
        """
        INSERT INTO raw_posts (channel_id, tg_message_id, album_message_ids, body,
                               posted_at, is_edited, content_hash)
        VALUES (%s, %s, %s::bigint[], %s, %s, %s, %s)
        ON CONFLICT (channel_id, tg_message_id) DO UPDATE SET
            album_message_ids = excluded.album_message_ids,
            body = excluded.body,
            posted_at = excluded.posted_at,
            is_edited = excluded.is_edited,
            content_hash = excluded.content_hash,
            fetched_at = now(),
            status = 'pending',
            processed_at = NULL,
            last_error = NULL
        WHERE raw_posts.content_hash <> excluded.content_hash
        RETURNING id, (xmax = 0)
        """,
        (
            channel_id,
            post.message_id,
            list(post.album_message_ids),
            post.body,
            post.posted_at,
            post.is_edited,
            post.content_hash,
        ),
    ).fetchone()
    if row:
        return row[0], "new" if row[1] else "updated"
    # Nothing changed: the upsert returns no row.
    existing = find_post(conn, channel_id, post.message_id)
    return existing.id, "unchanged"


def save_post(
    conn: psycopg.Connection,
    channel_id: int,
    post: Post,
    downloads: Mapping[int, tuple[Photo, StoredImage | None, int]],
    *,
    content_changed: bool,
) -> SaveResult:
    """Write a post and its photo rows in one transaction.

    ``downloads`` maps image_no to the photo just attempted, the file (None when
    the download failed) and the new number of failures in a row. Photos that
    were not attempted keep their row.
    """
    stale: list[str] = []
    with conn.transaction():
        post_id, outcome = _upsert_post(conn, channel_id, post)
        rows = post_images(conn, post_id)
        images_changed = False

        for image_no, (photo, stored, attempts) in downloads.items():
            old = rows.get(image_no)
            # A failed re-read of the same photo keeps what we already have.
            if (
                stored is None
                and old is not None
                and not content_changed
                and old.tg_message_id == photo.message_id
            ):
                conn.execute(
                    "UPDATE offer_images SET download_attempts = %s "
                    "WHERE raw_post_id = %s AND image_no = %s",
                    (attempts, post_id, image_no),
                )
                continue
            new_sha = stored.content_sha256 if stored else None
            new_key = stored.storage_key if stored else None
            if old is None or old.content_sha256 != new_sha:
                images_changed = True
            if old and old.storage_key and old.storage_key != new_key:
                stale.append(old.storage_key)
            conn.execute(
                """
                INSERT INTO offer_images (raw_post_id, image_no, tg_message_id,
                    source_url, storage_key, content_sha256, width, height,
                    download_attempts)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (raw_post_id, image_no) DO UPDATE SET
                    download_attempts = excluded.download_attempts,
                    tg_message_id = excluded.tg_message_id,
                    source_url = excluded.source_url,
                    storage_key = excluded.storage_key,
                    content_sha256 = excluded.content_sha256,
                    width = excluded.width,
                    height = excluded.height,
                    phash = CASE WHEN offer_images.content_sha256
                        IS DISTINCT FROM excluded.content_sha256
                        THEN NULL ELSE offer_images.phash END,
                    clip_emb = CASE WHEN offer_images.content_sha256
                        IS DISTINCT FROM excluded.content_sha256
                        THEN NULL ELSE offer_images.clip_emb END
                """,
                (
                    post_id,
                    image_no,
                    photo.message_id,
                    photo.url,
                    new_key,
                    new_sha,
                    stored.width if stored else None,
                    stored.height if stored else None,
                    attempts,
                ),
            )

        surplus = conn.execute(
            "DELETE FROM offer_images WHERE raw_post_id = %s AND image_no >= %s "
            "RETURNING storage_key",
            (post_id, len(post.photos)),
        ).fetchall()
        if surplus:
            images_changed = True
            stale.extend(key for (key,) in surplus if key)

        if images_changed and outcome == "unchanged":
            conn.execute(
                "UPDATE raw_posts SET status = 'pending', processed_at = NULL, "
                "last_error = NULL WHERE id = %s",
                (post_id,),
            )
            outcome = "updated"
    return SaveResult(outcome, tuple(stale))


def key_in_use(conn: psycopg.Connection, storage_key: str) -> bool:
    return conn.execute(
        "SELECT EXISTS (SELECT 1 FROM offer_images WHERE storage_key = %s)",
        (storage_key,),
    ).fetchone()[0]


def photo_retries(
    conn: psycopg.Connection, channel_id: int, cutoff: datetime, max_attempts: int
) -> list[RetryPost]:
    """Recent posts with a photo that failed fewer than ``max_attempts`` times."""
    rows = conn.execute(
        """
        SELECT p.tg_message_id, p.album_message_ids
        FROM raw_posts p
        WHERE p.channel_id = %s AND p.posted_at >= %s AND EXISTS (
            SELECT 1 FROM offer_images i
            WHERE i.raw_post_id = p.id
                AND i.download_attempts > 0 AND i.download_attempts < %s
        )
        ORDER BY p.tg_message_id DESC
        """,
        (channel_id, cutoff, max_attempts),
    ).fetchall()
    return [RetryPost(key, max(album, default=key)) for key, album in rows]


def count_missed_retry(
    conn: psycopg.Connection, channel_id: int, message_id: int, max_attempts: int
) -> list[int]:
    """Count a failure for the waiting photos of a post that could not be re-read.

    Return the new number of failures of each of these photos.
    """
    rows = conn.execute(
        """
        UPDATE offer_images i SET download_attempts = i.download_attempts + 1
        FROM raw_posts p
        WHERE i.raw_post_id = p.id AND p.channel_id = %s AND p.tg_message_id = %s
            AND i.download_attempts > 0 AND i.download_attempts < %s
        RETURNING i.download_attempts
        """,
        (channel_id, message_id, max_attempts),
    ).fetchall()
    return [attempts for (attempts,) in rows]


def save_progress(
    conn: psycopg.Connection,
    channel_id: int,
    last_message_id: int,
    backfill_before: int | None,
) -> None:
    """Both resume points in one statement, so an interruption cannot split them."""
    conn.execute(
        "UPDATE channels SET last_message_id = GREATEST(last_message_id, %s), "
        "backfill_before = %s WHERE id = %s",
        (last_message_id, backfill_before, channel_id),
    )


def mark_polled(
    conn: psycopg.Connection, channel_id: int, last_message_id: int, note: str | None
) -> None:
    conn.execute(
        "UPDATE channels SET last_message_id = GREATEST(last_message_id, %s), "
        "last_polled_at = now(), error_count = 0, last_error = %s WHERE id = %s",
        (last_message_id, note[:MAX_ERROR] if note else None, channel_id),
    )


def mark_failed(conn: psycopg.Connection, channel_id: int, error: str) -> None:
    conn.execute(
        "UPDATE channels SET last_polled_at = now(), error_count = error_count + 1, "
        "last_error = %s WHERE id = %s",
        (error.replace("\x00", "")[:MAX_ERROR], channel_id),
    )
