"""Writing to PostgreSQL. Skipped when no test database answers (see conftest)."""

from datetime import datetime, timedelta, timezone

import pytest

from lguitou_ingest import collector, db
from lguitou_ingest.net import RateLimited, Response
from lguitou_ingest.storage import LocalStorage

CHANNEL = "synthetic_shop"
PHOTO_A = "https://cdn4.telesco.pe/file/synthetic-a.jpg"
PHOTO_B = "https://cdn4.telesco.pe/file/synthetic-b.jpg"
PHOTO_C = "https://cdn4.telesco.pe/file/synthetic-c.jpg"


@pytest.fixture
def storage(tmp_path):
    return LocalStorage(tmp_path / "images")


@pytest.fixture
def sync(db_conn, fetcher, storage):
    db.register_channel(db_conn, CHANNEL)

    def call(**options):
        channel = db.active_channels(db_conn, [CHANNEL], 1)[0]
        return collector.sync_channel(db_conn, fetcher, storage, channel, **options)

    return call


def rows(conn, query):
    return conn.execute(query).fetchall()


def value(conn, query):
    return conn.execute(query).fetchone()[0]


def stored_files(storage):
    return sorted(path.name for path in storage.root.rglob("*") if path.is_file())


def mark_processed(conn):
    conn.execute("UPDATE raw_posts SET status = 'processed', processed_at = now()")
    conn.execute(
        "UPDATE offer_images SET phash = %s::bit(64), clip_emb = %s::vector",
        ("1" * 64, "[" + ",".join(["1"] * 512) + "]"),
    )


def test_saves_posts_and_photos(db_conn, sync, storage, transport, build_page,
                                message, make_png):
    transport.page(build_page(message(1, photos=[PHOTO_A, PHOTO_B])))
    transport.photo(PHOTO_A, make_png(salt=b"a"))
    transport.photo(PHOTO_B, make_png(salt=b"b"))

    report = sync()

    assert (report.new, report.photos_saved, report.ok) == (1, 2, True)
    assert rows(db_conn, "SELECT tg_message_id, album_message_ids, status FROM raw_posts") == [
        (1, [1, 2], "pending")
    ]
    images = rows(
        db_conn,
        "SELECT image_no, tg_message_id, storage_key, width, height "
        "FROM offer_images ORDER BY image_no",
    )
    assert [(r[0], r[1], r[3], r[4]) for r in images] == [(0, 1, 8, 6), (1, 2, 8, 6)]
    assert all(storage.exists(r[2]) for r in images)
    assert value(db_conn, "SELECT last_message_id FROM channels") == 2
    assert value(db_conn, "SELECT last_polled_at IS NOT NULL FROM channels")


def test_second_read_changes_nothing(db_conn, sync, transport, build_page, message,
                                     make_png):
    transport.page(build_page(message(1, photos=[PHOTO_A])))
    transport.photo(PHOTO_A, make_png())
    sync()
    mark_processed(db_conn)
    transport.requests.clear()

    report = sync()

    assert (report.unchanged, report.new, report.updated) == (1, 0, 0)
    assert transport.requests == [f"https://t.me/s/{CHANNEL}"]
    assert value(db_conn, "SELECT status FROM raw_posts") == "processed"
    assert value(db_conn, "SELECT count(*) FROM raw_posts") == 1


def test_text_edit_resets_the_post(db_conn, sync, transport, build_page, message):
    when = datetime.now(timezone.utc) - timedelta(days=1)
    transport.page(build_page(message(1, text="before", when=when)))
    sync()
    db_conn.execute(
        "UPDATE raw_posts SET status = 'failed', processed_at = now(), last_error = 'x'"
    )
    transport.page(build_page(message(1, text="after", when=when, edited=True)))

    report = sync()

    assert report.updated == 1
    assert rows(
        db_conn,
        "SELECT body, status, processed_at, last_error, is_edited FROM raw_posts",
    ) == [("after", "pending", None, None, True)]


def test_replaced_photo_resets_hashes(db_conn, sync, storage, transport, build_page,
                                      message, make_png):
    transport.page(build_page(message(1, photos=[PHOTO_A])))
    transport.photo(PHOTO_A, make_png(salt=b"a"))
    sync()
    mark_processed(db_conn)
    before = stored_files(storage)
    # Same text, same photo count: only the picture changed.
    transport.page(build_page(message(1, photos=[PHOTO_B], edited=True)))
    transport.photo(PHOTO_B, make_png(salt=b"b"))

    report = sync()

    assert report.updated == 1
    assert rows(db_conn, "SELECT phash, clip_emb FROM offer_images") == [(None, None)]
    assert value(db_conn, "SELECT status FROM raw_posts") == "pending"
    assert len(stored_files(storage)) == 1 and stored_files(storage) != before


def test_same_photo_keeps_hashes(db_conn, sync, transport, build_page, message,
                                 make_png):
    transport.page(build_page(message(1, photos=[PHOTO_A])))
    transport.photo(PHOTO_A, make_png(salt=b"a"))
    sync()
    mark_processed(db_conn)
    transport.page(build_page(message(1, photos=[PHOTO_B], edited=True)))
    transport.photo(PHOTO_B, make_png(salt=b"a"))

    sync()

    assert value(db_conn, "SELECT phash IS NOT NULL FROM offer_images")
    assert value(db_conn, "SELECT status FROM raw_posts") == "processed"


def test_surplus_photos_are_deleted(db_conn, sync, storage, transport, build_page,
                                    message, make_png):
    transport.page(build_page(message(1, photos=[PHOTO_A, PHOTO_B])))
    transport.photo(PHOTO_A, make_png(salt=b"a"))
    transport.photo(PHOTO_B, make_png(salt=b"b"))
    sync()
    transport.page(build_page(message(1, photos=[PHOTO_A], edited=True)))

    sync()

    assert value(db_conn, "SELECT count(*) FROM offer_images") == 1
    assert len(stored_files(storage)) == 1


def test_failed_photo_is_retried(db_conn, sync, transport, build_page, message,
                                 make_png):
    transport.page(build_page(message(1), message(2, photos=[PHOTO_C]), message(3)))
    transport.routes[PHOTO_C] = Response(404, {})

    report = sync()

    assert report.photo_failures == 1 and not report.ok
    assert value(db_conn, "SELECT last_message_id FROM channels") == 3
    assert rows(
        db_conn,
        "SELECT storage_key, content_sha256, download_attempts FROM offer_images",
    ) == [(None, None, 1)]
    mark_processed(db_conn)
    transport.photo(PHOTO_C, make_png())

    assert sync().ok
    assert value(db_conn, "SELECT storage_key IS NOT NULL FROM offer_images")
    assert value(db_conn, "SELECT download_attempts FROM offer_images") == 0
    assert value(
        db_conn, "SELECT status FROM raw_posts WHERE tg_message_id = 2"
    ) == "pending"


def test_old_posts_are_not_collected(db_conn, sync, transport, build_page, message):
    now = datetime.now(timezone.utc)
    transport.page(build_page(
        message(1, when=now - timedelta(days=61)),
        message(2, when=now - timedelta(days=59)),
        message(3),
    ))

    report = sync()

    assert (report.too_old, report.new) == (1, 2)
    assert rows(
        db_conn, "SELECT tg_message_id FROM raw_posts ORDER BY tg_message_id"
    ) == [(2,), (3,)]


def test_first_read_resumes_where_it_stopped(db_conn, sync, transport, build_page,
                                             message):
    old = datetime.now(timezone.utc) - timedelta(days=61)
    transport.page(build_page(message(30)))
    transport.page(build_page(message(20)), before=30)
    transport.page(build_page(message(10, when=old)), before=20)
    state = "SELECT last_message_id, backfill_before FROM channels"

    assert sync(backfill_pages=1).backfill_pending
    assert rows(db_conn, state) == [(30, 30)]

    assert not sync().backfill_pending
    assert rows(db_conn, state) == [(30, None)]
    assert value(db_conn, "SELECT count(*) FROM raw_posts") == 2


def test_failing_photo_is_counted_and_given_up(db_conn, sync, transport, build_page,
                                               message):
    transport.page(build_page(message(10, photos=[PHOTO_C, PHOTO_B])))
    transport.routes[PHOTO_C] = transport.routes[PHOTO_B] = Response(404, {})
    transport.page(build_page(), before=10)
    sync()
    db_conn.execute("UPDATE channels SET last_message_id = 50")
    transport.page(build_page(message(50)))
    # Read again once, then the post disappears.
    transport.page(build_page(message(10, photos=[PHOTO_C, PHOTO_B])), before=12)
    attempts = "SELECT download_attempts FROM offer_images ORDER BY image_no"

    sync()
    assert rows(db_conn, attempts) == [(2,), (2,)]

    transport.page(build_page(message(9)), before=12)
    for _ in range(collector.MAX_PHOTO_ATTEMPTS - 2):
        sync()
    assert rows(db_conn, attempts) == [(5,), (5,)]
    transport.requests.clear()

    assert sync().ok
    assert transport.requests == [f"https://t.me/s/{CHANNEL}"]


def test_gap_keeps_the_resume_point(db_conn, sync, transport, build_page, message):
    db_conn.execute("UPDATE channels SET last_message_id = 3")
    transport.page(build_page(message(50)))

    report = sync(max_pages=1)

    assert not report.complete
    assert value(db_conn, "SELECT last_message_id FROM channels") == 3
    assert "gap" in value(db_conn, "SELECT last_error FROM channels")


def test_resume_point_never_goes_back(db_conn, sync, transport, build_page, message):
    db_conn.execute("UPDATE channels SET last_message_id = 100")
    transport.page(build_page(message(50)))

    sync()

    assert value(db_conn, "SELECT last_message_id FROM channels") == 100


def test_removed_channel_is_neither_selected_nor_revived(db_conn):
    db.register_channel(db_conn, CHANNEL)
    db_conn.execute("UPDATE channels SET status = 'removed'")

    assert db.register_channel(db_conn, CHANNEL) == "removed"
    assert db.active_channels(db_conn, None, 5) == []


def test_removal_during_a_run_leaves_nothing(db_conn, fetcher, storage, transport,
                                             build_page, message, make_png):
    db.register_channel(db_conn, CHANNEL)
    channels = db.active_channels(db_conn, None, 5)
    db_conn.execute("UPDATE channels SET status = 'removed'")
    transport.page(build_page(message(1, photos=[PHOTO_A])))

    assert collector.run(db_conn, fetcher, storage, channels)

    assert value(db_conn, "SELECT count(*) FROM raw_posts") == 0
    assert transport.requests == [f"https://t.me/s/{CHANNEL}"]
    assert value(db_conn, "SELECT error_count FROM channels") == 0


def test_a_broken_channel_does_not_stop_the_others(db_conn, fetcher, storage,
                                                   transport, build_page, message):
    db.register_channel(db_conn, "broken_channel")
    db.register_channel(db_conn, CHANNEL)
    transport.page("<html></html>", channel="broken_channel")
    transport.page(build_page(message(1)))

    ok = collector.run(db_conn, fetcher, storage, db.active_channels(db_conn, None, 5))

    assert not ok
    assert value(db_conn, "SELECT count(*) FROM raw_posts") == 1
    assert rows(
        db_conn, "SELECT error_count FROM channels ORDER BY id"
    ) == [(1,), (0,)]


def test_flood_stops_the_run_and_leaves_no_file(db_conn, fetcher, storage, transport,
                                                build_page, message, make_png):
    db.register_channel(db_conn, CHANNEL)
    transport.page(build_page(message(1, photos=[PHOTO_A, PHOTO_B])))
    transport.photo(PHOTO_A, make_png())
    transport.routes[PHOTO_B] = Response(429, {"retry-after": "3600"})

    with pytest.raises(RateLimited):
        collector.run(db_conn, fetcher, storage, db.active_channels(db_conn, None, 5))

    assert value(db_conn, "SELECT count(*) FROM raw_posts") == 0
    assert stored_files(storage) == []
    assert "FLOOD" in value(db_conn, "SELECT last_error FROM channels")


def test_only_one_run_at_a_time(db_conn):
    import psycopg

    assert db.try_run_lock(db_conn)
    with psycopg.connect(db_conn.info.dsn, password=db_conn.info.password,
                         autocommit=True) as other:
        assert not db.try_run_lock(other)
