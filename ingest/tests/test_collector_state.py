"""Resume points, age window and photo retries, without a database.

``FakeDb`` replaces the SQL functions of ``lguitou_ingest.db`` in memory. The
decisions under test are in the collector. The SQL itself is only covered by
test_collector_db.py. Pages are SYNTHETIC.
"""

import dataclasses
from datetime import datetime, timedelta, timezone

import pytest

from lguitou_ingest import collector, db
from lguitou_ingest.__main__ import _parse_args
from lguitou_ingest.net import RateLimited, Response
from lguitou_ingest.storage import LocalStorage

CHANNEL = "synthetic_shop"
LATEST = f"https://t.me/s/{CHANNEL}"
PHOTO = "https://cdn4.telesco.pe/file/synthetic-a.jpg"
OTHER = "https://cdn4.telesco.pe/file/synthetic-b.jpg"
LIMIT = collector.MAX_PHOTO_ATTEMPTS


def before(message_id):
    return f"{LATEST}?before={message_id}"


class FakeDb:
    """One channel, its posts and photo rows."""

    closed = False

    def __init__(self):
        self.status = "active"
        self.last_message_id = 0
        self.backfill_before = None
        self.last_error = None
        # message id -> (parser.Post, content hash)
        self.posts = {}
        # (message id, image_no) -> db.ImageRow
        self.images = {}

    def channel(self):
        return db.Channel(1, CHANNEL, self.last_message_id, self.backfill_before)

    def channel_status(self, conn, channel_id):
        return self.status

    def find_post(self, conn, channel_id, message_id):
        if message_id not in self.posts:
            return None
        return db.ExistingPost(message_id, self.posts[message_id][1])

    def post_images(self, conn, post_id):
        return {no: row for (key, no), row in self.images.items() if key == post_id}

    def save_post(self, conn, channel_id, post, downloads, *, content_changed):
        key = post.message_id
        outcome = (
            "new" if key not in self.posts
            else "updated" if content_changed
            else "unchanged"
        )
        self.posts[key] = (post, post.content_hash)
        stale = []
        for no, (photo, stored, attempts) in downloads.items():
            old = self.images.get((key, no))
            if (
                stored is None and old is not None and not content_changed
                and old.tg_message_id == photo.message_id
            ):
                self.images[key, no] = dataclasses.replace(
                    old, download_attempts=attempts
                )
                continue
            new_key = stored.storage_key if stored else None
            if old and old.storage_key and old.storage_key != new_key:
                stale.append(old.storage_key)
            self.images[key, no] = db.ImageRow(
                photo.message_id, photo.url, new_key,
                stored.content_sha256 if stored else None, attempts,
            )
        return db.SaveResult(outcome, tuple(stale))

    def key_in_use(self, conn, storage_key):
        return any(row.storage_key == storage_key for row in self.images.values())

    def photo_retries(self, conn, channel_id, cutoff, max_attempts):
        waiting = {
            key for (key, _), row in self.images.items()
            if 0 < row.download_attempts < max_attempts
        }
        return [
            db.RetryPost(key, max(self.posts[key][0].all_message_ids))
            for key in sorted(waiting, reverse=True)
            if self.posts[key][0].posted_at >= cutoff
        ]

    def count_missed_retry(self, conn, channel_id, message_id, max_attempts):
        counted = []
        for (key, no), row in list(self.images.items()):
            if key == message_id and 0 < row.download_attempts < max_attempts:
                attempts = row.download_attempts + 1
                self.images[key, no] = dataclasses.replace(
                    row, download_attempts=attempts
                )
                counted.append(attempts)
        return counted

    def save_progress(self, conn, channel_id, last_message_id, backfill_before):
        self.last_message_id = max(self.last_message_id, last_message_id)
        self.backfill_before = backfill_before

    def mark_polled(self, conn, channel_id, last_message_id, note):
        self.last_message_id = max(self.last_message_id, last_message_id)
        self.last_error = note

    def mark_failed(self, conn, channel_id, error):
        self.last_error = error


@pytest.fixture
def store(monkeypatch):
    fake = FakeDb()
    for name in (
        "channel_status", "find_post", "post_images", "save_post", "key_in_use",
        "photo_retries", "count_missed_retry", "save_progress", "mark_polled",
        "mark_failed",
    ):
        monkeypatch.setattr(db, name, getattr(fake, name))
    return fake


@pytest.fixture
def storage(tmp_path):
    return LocalStorage(tmp_path / "images")


@pytest.fixture
def sync(store, fetcher, storage):
    def call(**options):
        return collector.sync_channel(
            store, fetcher, storage, store.channel(), **options
        )

    return call


@pytest.fixture
def aged(message):
    """A message posted ``days`` ago."""

    def make(message_id, days, **options):
        when = datetime.now(timezone.utc) - timedelta(days=days)
        return message(message_id, when=when, **options)

    return make


@pytest.fixture
def history(transport, build_page, aged):
    """``count`` pages of one post each, newest first, then one 61 days old.

    Message ids go down by 10. Every page but the last is inside the window.
    """

    def make(count, newest=100):
        ids = [newest - 10 * index for index in range(count + 1)]
        for index, message_id in enumerate(ids):
            days = 61 if index == count else 1 + index
            transport.page(
                build_page(aged(message_id, days)),
                before=ids[index - 1] if index else None,
            )
        return ids

    return make


@pytest.fixture
def first_page(transport, build_page):
    """A channel of one page: nothing older than message ``lowest``."""

    def make(html, lowest):
        transport.page(html)
        transport.page(build_page(), before=lowest)

    return make


# First read and backfill (D1).


def test_first_read_goes_past_the_page_limit_of_new_messages(
    sync, store, transport, history
):
    ids = history(12, newest=200)

    report = sync()

    assert sorted(store.posts) == sorted(ids[:-1])
    assert report.pages == 13 > collector.DEFAULT_MAX_PAGES
    assert (report.complete, report.backfill_pending, report.ok) == (True, False, True)
    assert (store.last_message_id, store.backfill_before) == (200, None)


def test_first_read_stops_at_the_cap_and_resumes(
    sync, store, transport, history, build_page, aged
):
    history(6)

    first = sync(backfill_pages=3)

    assert sorted(store.posts) == [80, 90, 100]
    assert first.backfill_pending and first.ok
    assert (store.last_message_id, store.backfill_before) == (100, 80)
    assert "before message 80" in store.last_error
    transport.requests.clear()

    second = sync(backfill_pages=3)

    # New messages first, then on from where the first read stopped.
    assert transport.requests == [LATEST, before(80), before(70), before(60)]
    assert sorted(store.posts) == [50, 60, 70, 80, 90, 100]
    assert second.backfill_pending
    assert store.backfill_before == 50

    third = sync(backfill_pages=3)

    # The page of 61 days ago ends the backfill. Its post is not collected.
    assert transport.requests[-1] == before(50)
    assert 40 not in store.posts and third.too_old == 1
    assert not third.backfill_pending
    assert (store.last_message_id, store.backfill_before) == (100, None)
    transport.requests.clear()

    sync()

    assert transport.requests == [LATEST]


@pytest.mark.parametrize(
    "failure", [Response(429, {"retry-after": "3600"}), Response(404, {})],
    ids=["flood", "http-error"],
)
def test_interrupted_first_read_keeps_what_was_read(
    store, fetcher, storage, transport, history, failure
):
    history(4)
    working = transport.routes[before(80)]
    transport.routes[before(80)] = failure
    run = lambda: collector.run(store, fetcher, storage, [store.channel()])

    if failure.status == 429:
        with pytest.raises(RateLimited):
            run()
    else:
        assert not run()

    assert sorted(store.posts) == [80, 90, 100]
    assert (store.last_message_id, store.backfill_before) == (100, 80)
    transport.routes[before(80)] = working
    transport.requests.clear()

    assert run()

    assert transport.requests == [LATEST, before(80), before(70)]
    assert sorted(store.posts) == [70, 80, 90, 100]
    assert store.backfill_before is None


def test_a_failed_first_page_leaves_the_channel_unread(
    store, fetcher, storage, transport
):
    transport.routes[LATEST] = Response(404, {})

    assert not collector.run(store, fetcher, storage, [store.channel()])

    assert (store.last_message_id, store.backfill_before) == (0, None)


def test_new_messages_are_read_while_the_backfill_is_pending(
    sync, store, transport, history, build_page, aged
):
    history(4)
    sync(backfill_pages=2)
    assert store.backfill_before == 90
    transport.page(build_page(aged(100, 1), aged(110, 0)))

    sync(backfill_pages=1)

    assert 110 in store.posts and 80 in store.posts
    assert (store.last_message_id, store.backfill_before) == (110, 80)


def test_a_gap_does_not_stop_the_backfill(sync, store, transport, build_page, aged):
    store.last_message_id, store.backfill_before = 100, 80
    transport.page(build_page(aged(200, 0)))
    transport.page(build_page(aged(70, 61)), before=80)

    report = sync(max_pages=1)

    assert not report.complete and not report.ok
    assert (store.last_message_id, store.backfill_before) == (100, None)
    assert "gap" in store.last_error


def test_removal_during_the_backfill_stops_it(
    store, fetcher, storage, transport, history
):
    history(4)
    get = transport.get

    def remove_then_answer(url, headers, max_bytes):
        if url == before(90):
            store.status = "removed"
        return get(url, headers, max_bytes)

    transport.get = remove_then_answer

    assert collector.run(store, fetcher, storage, [store.channel()])

    assert sorted(store.posts) == [90, 100]
    assert transport.requests[-1] == before(90)
    assert store.backfill_before == 90


def test_backfill_keeps_the_pauses_between_pages(sync, history, fake_time):
    history(4)

    sync()

    assert fake_time.sleeps == [3.0] * 4


# Age window (D5).


def test_a_59_day_old_post_is_collected(sync, store, transport, build_page, aged):
    # Default window: a shorter one would stop before, or skip, message 20.
    transport.page(build_page(aged(40, 1)))
    transport.page(build_page(aged(30, 30)), before=40)
    transport.page(build_page(aged(10, 61), aged(20, 59)), before=30)

    report = sync()

    assert sorted(store.posts) == [20, 30, 40]
    assert report.too_old == 1 and not report.backfill_pending


# Photos that fail (D4).


def photo_rows(store):
    return [
        (row.storage_key is not None, row.download_attempts)
        for _, row in sorted(store.images.items())
    ]


def test_a_failed_photo_does_not_hold_the_cursor(
    sync, store, transport, build_page, message, make_png
):
    transport.page(build_page(message(1, photos=[PHOTO]), message(2)))
    transport.routes[PHOTO] = Response(404, {})

    report = sync()

    assert (report.photo_failures, report.ok) == (1, False)
    assert store.last_message_id == 2
    assert photo_rows(store) == [(False, 1)]
    transport.photo(PHOTO, make_png())

    assert sync().ok
    assert photo_rows(store) == [(True, 0)]


def test_a_photo_is_given_up_after_the_limit(
    sync, store, transport, build_page, message
):
    transport.page(build_page(message(1, photos=[PHOTO])))
    transport.routes[PHOTO] = Response(404, {})

    reports = [sync() for _ in range(LIMIT)]

    assert [r.photos_given_up for r in reports] == [0] * (LIMIT - 1) + [1]
    assert "given up" in store.last_error
    assert photo_rows(store) == [(False, LIMIT)]
    transport.requests.clear()

    report = sync()

    assert report.ok and report.photo_failures == 0
    assert transport.requests == [LATEST]


def test_an_older_failed_photo_is_retried_through_its_own_page(
    sync, store, transport, first_page, build_page, message, make_png
):
    first_page(build_page(message(10, photos=[PHOTO])), 10)
    transport.routes[PHOTO] = Response(404, {})
    sync()
    # Message 10 has left the latest page.
    transport.page(build_page(message(50), message(51)))
    transport.page(build_page(message(10, photos=[PHOTO])), before=11)
    store.last_message_id = 50
    transport.photo(PHOTO, make_png())
    transport.requests.clear()

    report = sync()

    assert transport.requests == [LATEST, before(11), PHOTO]
    assert report.ok and photo_rows(store) == [(True, 0)]
    assert store.last_message_id == 51


def test_a_gap_cannot_keep_a_photo_retrying_forever(
    sync, store, transport, first_page, build_page, message
):
    first_page(build_page(message(10, photos=[PHOTO])), 10)
    transport.routes[PHOTO] = Response(404, {})
    sync()
    # So many new messages that the forward read never gets back to message 10.
    transport.page(build_page(message(500)))
    transport.page(build_page(message(10, photos=[PHOTO])), before=11)

    for _ in range(LIMIT - 1):
        sync(max_pages=1)

    assert photo_rows(store) == [(False, LIMIT)]
    transport.requests.clear()
    sync(max_pages=1)
    assert transport.requests == [LATEST]


@pytest.mark.parametrize("answer", ["deleted", "http-error"])
def test_a_post_that_cannot_be_read_again_is_given_up(
    sync, store, transport, first_page, build_page, message, answer
):
    first_page(build_page(message(10, photos=[PHOTO])), 10)
    transport.routes[PHOTO] = Response(404, {})
    sync()
    store.last_message_id = 50
    transport.page(build_page(message(50)))
    if answer == "deleted":
        transport.page(build_page(message(9)), before=11)
    else:
        transport.routes[before(11)] = Response(404, {})

    reports = [sync() for _ in range(LIMIT - 1)]

    assert reports[-1].photos_given_up == 1
    assert photo_rows(store) == [(False, LIMIT)]
    assert 9 not in store.posts
    transport.requests.clear()
    assert sync().ok
    assert transport.requests == [LATEST]


def test_retry_pages_are_capped(
    sync, store, transport, first_page, build_page, message
):
    first_page(
        build_page(message(10, photos=[PHOTO]), message(20, photos=[OTHER])), 10
    )
    transport.routes[PHOTO] = transport.routes[OTHER] = Response(404, {})
    sync()
    store.last_message_id = 50
    transport.page(build_page(message(50)))
    transport.page(build_page(message(20, photos=[OTHER])), before=21)
    transport.requests.clear()

    sync(max_pages=1)

    assert transport.requests == [LATEST, before(21), OTHER]


def test_an_album_is_retried_below_its_last_message(
    sync, store, transport, first_page, build_page, message, make_png
):
    album = build_page(message(10, photos=[PHOTO, OTHER]))
    first_page(album, 10)
    transport.photo(PHOTO, make_png(salt=b"a"))
    transport.routes[OTHER] = Response(404, {})
    sync()
    store.last_message_id = 50
    transport.page(build_page(message(50)))
    transport.page(album, before=12)
    transport.photo(OTHER, make_png(salt=b"b"))

    assert sync().ok
    assert photo_rows(store) == [(True, 0), (True, 0)]


def test_a_changed_post_gets_new_attempts(
    sync, store, transport, build_page, message
):
    transport.page(build_page(message(1, text="before", photos=[PHOTO])))
    transport.routes[PHOTO] = Response(404, {})
    for _ in range(LIMIT):
        sync()
    transport.page(build_page(message(1, text="after", photos=[PHOTO], edited=True)))

    report = sync()

    assert report.photo_failures == 1
    assert photo_rows(store) == [(False, 1)]


def test_a_failed_replacement_keeps_the_old_file_and_is_given_up(
    sync, store, storage, transport, build_page, message, make_png
):
    transport.page(build_page(message(1, photos=[PHOTO])))
    transport.photo(PHOTO, make_png())
    sync()
    kept = store.images[1, 0].storage_key
    transport.page(build_page(message(1, photos=[OTHER], edited=True)))
    transport.routes[OTHER] = Response(404, {})

    for _ in range(LIMIT):
        sync()

    assert photo_rows(store) == [(True, LIMIT)]
    assert store.images[1, 0].storage_key == kept and storage.exists(kept)
    transport.requests.clear()
    assert sync().ok
    assert transport.requests == [LATEST]


# Command line.


def test_backfill_pages_option():
    assert _parse_args([]).backfill_pages == collector.DEFAULT_BACKFILL_PAGES
    assert _parse_args(["--backfill-pages", "7"]).backfill_pages == 7
    with pytest.raises(SystemExit):
        _parse_args(["--backfill-pages", "201"])
