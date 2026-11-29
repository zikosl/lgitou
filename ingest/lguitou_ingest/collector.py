"""Read channels page by page and save their posts and photos."""

import hashlib
import logging
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import psycopg

from lguitou_ingest import db
from lguitou_ingest.images import ImageError, inspect_image
from lguitou_ingest.net import MEDIA, PAGE, Fetcher, NetError, RateLimited, RedirectRefused
from lguitou_ingest.parser import Page, ParseError, Photo, Post, parse_page
from lguitou_ingest.storage import Storage, image_key

log = logging.getLogger(__name__)

# Search results never show an offer older than 60 days
# (docs/review/package-final.md, R2-04), so older posts are not collected.
DEFAULT_MAX_AGE_DAYS = 60
DEFAULT_MAX_PAGES = 5


class ChannelUnavailable(Exception):
    """No public preview: private, group, user, unknown name or preview off."""


class ChannelStopped(Exception):
    """The channel stopped being active while it was being read."""


def fetch_page(fetcher: Fetcher, username: str, before: int | None = None) -> bytes:
    path = f"/s/{username}"
    url = f"https://t.me{path}" + (f"?before={before}" if before else "")
    try:
        response = fetcher.get(
            url,
            PAGE,
            allow_redirect=lambda target: urlsplit(target).path.rstrip("/").lower()
            == path,
        )
    except RedirectRefused as error:
        raise ChannelUnavailable(
            f"{username}: no public channel preview (redirected to {error.location})"
        ) from error
    content_type = response.headers.get("content-type", "")
    if "text/html" not in content_type.lower():
        raise ParseError(f"expected HTML, got content type {content_type!r}")
    return response.body


def decode_page(body: bytes) -> str:
    return body.decode("utf-8", errors="replace")


@dataclass
class Fetched:
    # Ascending message id.
    posts: list[Post]
    highest_id: int
    # False when the page limit was hit before reaching known or old posts.
    complete: bool
    pages: int
    skipped: int
    warnings: list[str] = field(default_factory=list)


def fetch_channel(
    fetcher: Fetcher,
    username: str,
    *,
    after_id: int,
    cutoff: datetime,
    max_pages: int,
) -> Fetched:
    """Read the latest page, then go back until ``after_id`` or ``cutoff``."""
    posts: dict[int, Post] = {}
    skipped: set[int] = set()
    warnings: list[str] = []
    highest = 0
    pages = 0
    before: int | None = None
    complete = False

    while pages < max_pages:
        page: Page = parse_page(
            decode_page(fetch_page(fetcher, username, before)), username
        )
        pages += 1
        warnings.extend(page.warnings)
        if not page.message_ids:
            if before is None:
                raise ParseError(
                    "no message on the latest page: empty channel or markup changed"
                )
            complete = True
            break
        lowest = min(page.message_ids)
        if before is not None and lowest >= before:
            raise ParseError(f"paging did not go back before message {before}")

        posts.update({post.message_id: post for post in page.posts})
        skipped.update(message_id for message_id, _ in page.skipped)
        highest = max(highest, max(page.message_ids))

        reached_known = after_id > 0 and lowest <= after_id + 1
        reached_old = (
            page.oldest_posted_at is not None and page.oldest_posted_at < cutoff
        )
        if reached_known or reached_old or lowest <= 1:
            complete = True
            break
        before = lowest

    return Fetched(
        posts=[posts[key] for key in sorted(posts)],
        highest_id=highest,
        complete=complete,
        pages=pages,
        skipped=len(skipped),
        warnings=warnings,
    )


def download_photo(
    fetcher: Fetcher, storage: Storage, channel_id: int, photo: Photo
) -> db.StoredImage:
    data = fetcher.get(photo.url, MEDIA).body
    info = inspect_image(data)
    digest = hashlib.sha256(data).hexdigest()
    key = image_key(channel_id, digest, info.extension)
    storage.put(key, data)
    return db.StoredImage(key, digest, info.width, info.height)


def _needs_download(
    storage: Storage,
    post: Post,
    photo: Photo,
    old: db.ImageRow | None,
    content_changed: bool,
) -> bool:
    if old is None or old.storage_key is None or content_changed:
        return True
    if not storage.exists(old.storage_key):
        return True
    # A photo can be replaced without changing the text or the photo count.
    return post.is_edited and old.source_url != photo.url


def _discard(
    conn: psycopg.Connection, storage: Storage, keys: Iterable[str]
) -> None:
    """Delete the files that no row points to."""
    for key in set(keys):
        if not db.key_in_use(conn, key):
            storage.delete(key)


@dataclass
class Report:
    username: str
    pages: int = 0
    new: int = 0
    updated: int = 0
    unchanged: int = 0
    too_old: int = 0
    skipped: int = 0
    photos_saved: int = 0
    photo_failures: int = 0
    complete: bool = True
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.complete and not self.photo_failures

    def summary(self) -> str:
        return (
            f"{self.username}: pages={self.pages} new={self.new} "
            f"updated={self.updated} unchanged={self.unchanged} "
            f"too_old={self.too_old} skipped={self.skipped} "
            f"photos={self.photos_saved} photo_failures={self.photo_failures} "
            f"complete={'yes' if self.complete else 'no'}"
        )


def _sync_post(
    conn: psycopg.Connection,
    fetcher: Fetcher,
    storage: Storage,
    channel: db.Channel,
    post: Post,
    existing: db.ExistingPost | None,
    report: Report,
) -> bool:
    """Save one post. Return False when one of its photos could not be read."""
    rows = db.post_images(conn, existing.id) if existing else {}
    changed = existing is None or existing.content_hash != post.content_hash
    downloads: dict[int, tuple[Photo, db.StoredImage | None]] = {}
    written: list[str] = []
    complete = True
    try:
        for image_no, photo in enumerate(post.photos):
            if not _needs_download(storage, post, photo, rows.get(image_no), changed):
                continue
            try:
                stored = download_photo(fetcher, storage, channel.id, photo)
            except (NetError, ImageError) as error:
                log.error(
                    "%s/%s: photo %s not saved: %s",
                    channel.username, post.message_id, image_no, error,
                )
                report.photo_failures += 1
                complete = False
                stored = None
            else:
                written.append(stored.storage_key)
                report.photos_saved += 1
            downloads[image_no] = (photo, stored)
        result = db.save_post(
            conn, channel.id, post, downloads, content_changed=changed
        )
    except BaseException:
        # Leave no file behind for a post that was not recorded.
        try:
            _discard(conn, storage, written)
        except (psycopg.Error, OSError) as error:
            log.error("could not clean up photos of %s: %s", channel.username, error)
        raise
    _discard(conn, storage, result.stale_keys)
    setattr(report, result.outcome, getattr(report, result.outcome) + 1)
    return complete


def sync_channel(
    conn: psycopg.Connection,
    fetcher: Fetcher,
    storage: Storage,
    channel: db.Channel,
    *,
    max_pages: int = DEFAULT_MAX_PAGES,
    max_age_days: int = DEFAULT_MAX_AGE_DAYS,
    now: datetime | None = None,
) -> Report:
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=max_age_days)
    fetched = fetch_channel(
        fetcher,
        channel.username,
        after_id=channel.last_message_id,
        cutoff=cutoff,
        max_pages=max_pages,
    )
    report = Report(
        channel.username,
        pages=fetched.pages,
        skipped=fetched.skipped,
        complete=fetched.complete,
        warnings=list(fetched.warnings),
    )

    # Lowest recent post with a missing photo: the cursor stays below it.
    retry_from: int | None = None
    for post in fetched.posts:
        if db.channel_status(conn, channel.id) != "active":
            raise ChannelStopped(f"{channel.username} is no longer active")
        existing = db.find_post(conn, channel.id, post.message_id)
        recent = post.posted_at >= cutoff
        # Old posts are only revisited to apply edits to what we already hold.
        if existing is None and not recent:
            report.too_old += 1
            continue
        saved = _sync_post(conn, fetcher, storage, channel, post, existing, report)
        if not saved and recent and retry_from is None:
            retry_from = post.message_id

    cursor = fetched.highest_id
    if retry_from is not None:
        cursor = min(cursor, retry_from - 1)
    if not fetched.complete:
        if channel.last_message_id > 0:
            # Keep the resume point so a run with more pages can fill the gap.
            cursor = channel.last_message_id
            report.warnings.append(
                f"gap: more than {max_pages} pages since message "
                f"{channel.last_message_id}, run again with a higher --max-pages"
            )
        else:
            report.warnings.append(
                f"first read stopped after {max_pages} pages: older posts not read"
            )
    notes = list(report.warnings)
    if report.photo_failures:
        notes.append(f"{report.photo_failures} photo(s) not saved")
    db.mark_polled(conn, channel.id, cursor, "; ".join(notes) or None)
    return report


def run(
    conn: psycopg.Connection,
    fetcher: Fetcher,
    storage: Storage,
    channels: list[db.Channel],
    **options,
) -> bool:
    """Sync every channel. Return True when all went well.

    RateLimited is not caught here beyond recording it: the run stops.
    """
    ok = True
    for channel in channels:
        try:
            report = sync_channel(conn, fetcher, storage, channel, **options)
        except RateLimited as error:
            db.mark_failed(conn, channel.id, f"FLOOD: {error}")
            raise
        except ChannelStopped as error:
            log.warning("%s", error)
            continue
        except (ChannelUnavailable, NetError, ParseError, OSError, psycopg.Error) as error:
            if conn.closed:
                raise
            if db.channel_status(conn, channel.id) != "active":
                log.warning("%s: removed or paused during the run", channel.username)
                continue
            log.error("%s: %s: %s", channel.username, type(error).__name__, error)
            db.mark_failed(conn, channel.id, f"{type(error).__name__}: {error}")
            ok = False
            continue
        for warning in report.warnings:
            log.warning("%s: %s", channel.username, warning)
        log.info("%s", report.summary())
        ok = ok and report.ok
    return ok
