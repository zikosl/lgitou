"""Read channels page by page and save their posts and photos.

A channel has two resume points. ``last_message_id`` goes forward: new posts.
``backfill_before`` goes back: it is set while the first read has not yet covered
the whole age window, and is saved after every page. Failed photos hold neither
of them: their post is read again, a limited number of times.
"""

import hashlib
import logging
from collections.abc import Callable, Iterable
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
# Pages per channel and per run to look for new messages.
DEFAULT_MAX_PAGES = 5
# Safety cap per channel and per run for the first read, which goes back through
# the whole age window. An estimate: the next run resumes where this one stopped.
DEFAULT_BACKFILL_PAGES = 100
# Runs in which a photo may fail before it is given up.
MAX_PHOTO_ATTEMPTS = 5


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
    # Where to continue going back. None when complete.
    next_before: int | None = None


@dataclass(frozen=True)
class PageRead:
    """One page, handed over as soon as it is read."""

    # Ascending message id.
    posts: list[Post]
    # Highest message id seen since the start of this read.
    highest_id: int
    # Where the next page starts. None when nothing is left to read.
    next_before: int | None


def fetch_channel(
    fetcher: Fetcher,
    username: str,
    *,
    after_id: int,
    cutoff: datetime,
    max_pages: int,
    before: int | None = None,
    on_page: Callable[[PageRead], None] | None = None,
) -> Fetched:
    """Read a page, then go back until ``after_id`` or ``cutoff``.

    Start at the latest page, or below message ``before``. ``on_page`` runs after
    each page, so what was read is kept if a later page fails.
    """
    posts: dict[int, Post] = {}
    skipped: set[int] = set()
    warnings: list[str] = []
    highest = 0
    pages = 0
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
            if on_page:
                on_page(PageRead([], highest, None))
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
        complete = reached_known or reached_old or lowest <= 1
        before = lowest
        if on_page:
            ordered = sorted(page.posts, key=lambda post: post.message_id)
            on_page(PageRead(ordered, highest, None if complete else before))
        if complete:
            break

    return Fetched(
        posts=[posts[key] for key in sorted(posts)],
        highest_id=highest,
        complete=complete,
        pages=pages,
        skipped=len(skipped),
        warnings=warnings,
        next_before=None if complete else before,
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


def _past_failures(
    old: db.ImageRow | None, photo: Photo, content_changed: bool
) -> int:
    """Failures in a row of this photo. A changed post starts again from zero."""
    if old is None or content_changed or old.tg_message_id != photo.message_id:
        return 0
    return old.download_attempts


def _needs_download(
    storage: Storage,
    post: Post,
    photo: Photo,
    old: db.ImageRow | None,
    content_changed: bool,
) -> bool:
    if old is None or content_changed:
        return True
    failures = _past_failures(old, photo, content_changed)
    if failures >= MAX_PHOTO_ATTEMPTS:
        # Given up, until the post itself changes.
        return False
    if failures or old.storage_key is None:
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
    photos_given_up: int = 0
    # False when new messages were left unread (gap).
    complete: bool = True
    # True while the first read has not covered the age window. Not a failure.
    backfill_pending: bool = False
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
            f"given_up={self.photos_given_up} "
            f"complete={'yes' if self.complete else 'no'} "
            f"backfill={'pending' if self.backfill_pending else 'done'}"
        )


def _give_up(report: Report, message_id: int) -> None:
    report.photos_given_up += 1
    report.warnings.append(
        f"message {message_id}: photo given up after {MAX_PHOTO_ATTEMPTS} attempts"
    )


def _sync_post(
    conn: psycopg.Connection,
    fetcher: Fetcher,
    storage: Storage,
    channel: db.Channel,
    post: Post,
    existing: db.ExistingPost | None,
    report: Report,
) -> None:
    """Save one post, with the photos that can be read."""
    rows = db.post_images(conn, existing.id) if existing else {}
    changed = existing is None or existing.content_hash != post.content_hash
    downloads: dict[int, tuple[Photo, db.StoredImage | None, int]] = {}
    written: list[str] = []
    given_up = 0
    try:
        for image_no, photo in enumerate(post.photos):
            old = rows.get(image_no)
            if not _needs_download(storage, post, photo, old, changed):
                continue
            attempts = 0
            try:
                stored = download_photo(fetcher, storage, channel.id, photo)
            except (NetError, ImageError) as error:
                attempts = _past_failures(old, photo, changed) + 1
                log.error(
                    "%s/%s: photo %s not saved (attempt %s of %s): %s",
                    channel.username, post.message_id, image_no,
                    attempts, MAX_PHOTO_ATTEMPTS, error,
                )
                report.photo_failures += 1
                given_up += attempts >= MAX_PHOTO_ATTEMPTS
                stored = None
            else:
                written.append(stored.storage_key)
                report.photos_saved += 1
            downloads[image_no] = (photo, stored, attempts)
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
    # Counted once the failures are recorded.
    for _ in range(given_up):
        _give_up(report, post.message_id)


def sync_channel(
    conn: psycopg.Connection,
    fetcher: Fetcher,
    storage: Storage,
    channel: db.Channel,
    *,
    max_pages: int = DEFAULT_MAX_PAGES,
    backfill_pages: int = DEFAULT_BACKFILL_PAGES,
    max_age_days: int = DEFAULT_MAX_AGE_DAYS,
    now: datetime | None = None,
) -> Report:
    """Read new posts, go on with an unfinished first read, then retry photos."""
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=max_age_days)
    report = Report(channel.username)
    # Posts handled in this run: a photo is tried once per run.
    seen: set[int] = set()

    def check_active() -> None:
        if db.channel_status(conn, channel.id) != "active":
            raise ChannelStopped(f"{channel.username} is no longer active")

    def save(posts: Iterable[Post]) -> None:
        check_active()
        for post in posts:
            if post.message_id in seen:
                continue
            seen.add(post.message_id)
            check_active()
            existing = db.find_post(conn, channel.id, post.message_id)
            # Old posts are only revisited to apply edits to what we already hold.
            if existing is None and post.posted_at < cutoff:
                report.too_old += 1
                continue
            _sync_post(conn, fetcher, storage, channel, post, existing, report)

    def read(**options) -> Fetched:
        fetched = fetch_channel(fetcher, channel.username, cutoff=cutoff, **options)
        report.pages += fetched.pages
        report.skipped += fetched.skipped
        report.warnings.extend(fetched.warnings)
        return fetched

    cursor = channel.last_message_id
    pending = channel.backfill_before

    if cursor == 0:
        # First read: the whole age window, saved page by page.
        def first_page(page: PageRead) -> None:
            save(page.posts)
            db.save_progress(conn, channel.id, page.highest_id, page.next_before)

        fetched = read(after_id=0, max_pages=backfill_pages, on_page=first_page)
        cursor = fetched.highest_id
        pending = fetched.next_before
    else:
        fetched = read(
            after_id=cursor,
            max_pages=max_pages,
            on_page=lambda page: save(page.posts),
        )
        if fetched.complete:
            cursor = max(cursor, fetched.highest_id)
            db.save_progress(conn, channel.id, cursor, pending)
        else:
            # Keep the resume point so a run with more pages can fill the gap.
            report.complete = False
            report.warnings.append(
                f"gap: more than {max_pages} pages since message "
                f"{cursor}, run again with a higher --max-pages"
            )

        if pending is not None:

            def older_page(page: PageRead) -> None:
                save(page.posts)
                db.save_progress(conn, channel.id, cursor, page.next_before)

            pending = read(
                after_id=0,
                before=pending,
                max_pages=backfill_pages,
                on_page=older_page,
            ).next_before

    if pending is not None:
        report.backfill_pending = True
        report.warnings.append(
            f"first read not finished after {backfill_pages} pages: "
            f"the next run goes on before message {pending}"
        )

    # Photos that failed in an earlier run, on posts not read again above.
    waiting = {
        post.message_id: post
        for post in db.photo_retries(conn, channel.id, cutoff, MAX_PHOTO_ATTEMPTS)
        if post.message_id not in seen
    }
    retry_pages = 0
    while waiting and retry_pages < max_pages:
        target = waiting[max(waiting)]
        retry_pages += 1
        found: list[Post] = []
        try:
            # The page that ends with this post: its photo addresses are fresh.
            page = parse_page(
                decode_page(
                    fetch_page(fetcher, channel.username, target.last_message_id + 1)
                ),
                channel.username,
            )
        except (NetError, ParseError) as error:
            log.error(
                "%s/%s: could not read the post again: %s",
                channel.username, target.message_id, error,
            )
        else:
            report.pages += 1
            found = [post for post in page.posts if post.message_id in waiting]
        save(found)
        for post in found:
            waiting.pop(post.message_id, None)
        if waiting.pop(target.message_id, None):
            # Deleted, unreadable or changed: it counts, so that retries end.
            check_active()
            for attempts in db.count_missed_retry(
                conn, channel.id, target.message_id, MAX_PHOTO_ATTEMPTS
            ):
                report.photo_failures += 1
                if attempts >= MAX_PHOTO_ATTEMPTS:
                    _give_up(report, target.message_id)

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
