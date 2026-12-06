"""Deletion of posts older than 60 days, on the test database. SYNTHETIC rows."""

import hashlib
from datetime import datetime, timedelta, timezone

import pytest

from lguitou_ingest import db, retention
from lguitou_ingest.__main__ import main as ingest_main
from lguitou_ingest.retention import Retention, purge_old_posts
from lguitou_ingest.storage import LocalStorage, image_key

NOW = datetime.now(timezone.utc)
VECTOR = "[" + ",".join(["0.5"] * 512) + "]"
TEXT_VECTOR = "[" + ",".join(["0.5"] * 1024) + "]"


class Rows:
    def __init__(self, conn, storage):
        self.conn = conn
        self.storage = storage
        self.messages = 0
        self.channel = conn.execute(
            "INSERT INTO channels (username, status) VALUES ('synthetic_shop', 'active') "
            "RETURNING id"
        ).fetchone()[0]

    def post(self, days_old):
        self.messages += 1
        return self.conn.execute(
            "INSERT INTO raw_posts (channel_id, tg_message_id, posted_at, content_hash) "
            "VALUES (%s, %s, %s, %s) RETURNING id",
            (self.channel, self.messages, NOW - timedelta(days=days_old), "0" * 64),
        ).fetchone()[0]

    def offer(self, post, *, days_old=None, product=None, item_no=0, embedded=False):
        offer = self.conn.execute(
            "INSERT INTO offers (raw_post_id, channel_id, item_no, product_id, posted_at) "
            "SELECT id, channel_id, %s, %s, coalesce(%s, posted_at) FROM raw_posts "
            "WHERE id = %s RETURNING id",
            (
                item_no,
                product,
                None if days_old is None else NOW - timedelta(days=days_old),
                post,
            ),
        ).fetchone()[0]
        if embedded:
            self.conn.execute(
                "UPDATE offers SET text_emb = %s::vector WHERE id = %s",
                (TEXT_VECTOR, offer),
            )
        return offer

    def photo(self, post, content, *, number=0, embedded=False):
        digest = hashlib.sha256(content).hexdigest()
        key = image_key(self.channel, digest, "png")
        self.storage.put(key, content)
        self.conn.execute(
            "INSERT INTO offer_images (raw_post_id, image_no, tg_message_id, "
            "storage_key, content_sha256, clip_emb) VALUES (%s, %s, 1, %s, %s, %s::vector)",
            (post, number, key, digest, VECTOR if embedded else None),
        )
        return key

    def product(self):
        return self.conn.execute(
            "INSERT INTO products (centroid) VALUES (%s::vector) RETURNING id", (VECTOR,)
        ).fetchone()[0]

    def ids(self, table):
        return {row[0] for row in self.conn.execute(f"SELECT id FROM {table}")}


@pytest.fixture
def storage(tmp_path):
    return LocalStorage(tmp_path / "images")


@pytest.fixture
def rows(db_conn, storage):
    return Rows(db_conn, storage)


def _old_and_new(rows):
    old, new = rows.post(61), rows.post(1)
    rows.offer(old, embedded=True)
    rows.offer(old, item_no=1)
    kept_offer = rows.offer(new, embedded=True)
    old_keys = [
        rows.photo(old, b"synthetic a", embedded=True),
        rows.photo(old, b"synthetic b", number=1),
    ]
    new_key = rows.photo(new, b"synthetic c", embedded=True)
    return old_keys, new, kept_offer, new_key


def test_an_old_post_goes_with_its_offers_photos_files_and_vectors(db_conn, rows, storage):
    old_keys, new, kept_offer, new_key = _old_and_new(rows)

    result = purge_old_posts(db_conn, storage, now=NOW)

    assert result == Retention(posts=1, offers=2, photos=2, embeddings=2, files=2)
    assert rows.ids("raw_posts") == {new}
    assert rows.ids("offers") == {kept_offer}
    assert len(rows.ids("offer_images")) == 1
    assert [storage.exists(key) for key in old_keys] == [False, False]
    assert storage.exists(new_key)


def test_a_dry_run_counts_the_same_and_deletes_nothing(db_conn, rows, storage):
    old_keys, *_ = _old_and_new(rows)

    result = purge_old_posts(db_conn, storage, now=NOW, dry_run=True)

    assert result == Retention(posts=1, offers=2, photos=2, embeddings=2, files=2)
    assert len(rows.ids("raw_posts")) == 2 and len(rows.ids("offers")) == 3
    assert all(storage.exists(key) for key in old_keys)


def test_the_limit_is_sixty_days(db_conn, rows, storage):
    rows.post(59.9)
    kept = rows.ids("raw_posts")
    rows.post(60.1)

    assert purge_old_posts(db_conn, storage, now=NOW).posts == 1
    assert rows.ids("raw_posts") == kept


def test_a_second_run_finds_nothing(db_conn, rows, storage):
    _old_and_new(rows)
    purge_old_posts(db_conn, storage, now=NOW)

    assert purge_old_posts(db_conn, storage, now=NOW) == Retention()


def test_a_recent_publication_keeps_the_post(db_conn, rows, storage):
    post = rows.post(90)
    rows.offer(post, days_old=5)
    key = rows.photo(post, b"synthetic a")

    assert purge_old_posts(db_conn, storage, now=NOW) == Retention()
    assert rows.ids("raw_posts") == {post} and storage.exists(key)


def test_a_file_still_used_by_a_recent_post_stays(db_conn, rows, storage):
    old, new = rows.post(70), rows.post(1)
    shared = rows.photo(old, b"same picture")
    rows.photo(new, b"same picture")

    result = purge_old_posts(db_conn, storage, now=NOW)

    assert (result.posts, result.photos, result.files) == (1, 1, 0)
    assert storage.exists(shared)


def test_a_file_shared_by_two_old_posts_is_deleted_once(db_conn, rows, storage):
    first, second = rows.post(70), rows.post(80)
    key = rows.photo(first, b"same picture")
    rows.photo(second, b"same picture")

    result = purge_old_posts(db_conn, storage, now=NOW)

    assert (result.posts, result.photos, result.files) == (2, 2, 1)
    assert not storage.exists(key)


def test_a_missing_file_does_not_block(db_conn, rows, storage):
    post = rows.post(70)
    storage.delete(rows.photo(post, b"synthetic a"))

    result = purge_old_posts(db_conn, storage, now=NOW)

    assert result.posts == 1 and result.failures == ()


def test_product_groups_are_deleted_or_emptied(db_conn, rows, storage):
    gone, reduced, untouched = rows.product(), rows.product(), rows.product()
    old, new = rows.post(70), rows.post(1)
    rows.offer(old, product=gone)
    rows.offer(old, product=reduced, item_no=1)
    rows.offer(new, product=reduced)
    rows.offer(new, product=untouched, item_no=1)

    result = purge_old_posts(db_conn, storage, now=NOW)

    assert (result.products_deleted, result.products_reset) == (1, 1)
    centroids = dict(
        db_conn.execute("SELECT id, centroid IS NULL FROM products").fetchall()
    )
    assert centroids == {reduced: True, untouched: False}


class Failing(LocalStorage):
    def __init__(self, root, bad_key, error):
        super().__init__(root)
        self.bad_key = bad_key
        self.error = error

    def delete(self, key):
        if key == self.bad_key:
            raise self.error
        super().delete(key)


def test_a_post_whose_file_resists_stays_for_the_next_run(db_conn, rows, storage):
    stuck, other = rows.post(70), rows.post(80)
    rows.offer(stuck)
    bad = rows.photo(stuck, b"synthetic a")
    rows.photo(other, b"synthetic b")
    failing = Failing(storage.root, bad, PermissionError("in use"))

    first = purge_old_posts(db_conn, failing, now=NOW)

    assert (first.posts, first.offers, first.files) == (1, 0, 1)
    assert first.failures == (f"{bad}: PermissionError",)
    assert rows.ids("raw_posts") == {stuck}

    second = purge_old_posts(db_conn, storage, now=NOW)

    assert (second.posts, second.offers, second.files) == (1, 1, 1)
    assert rows.ids("raw_posts") == set() and not storage.exists(bad)


def test_an_interrupted_run_keeps_the_rows(db_conn, rows, storage):
    post = rows.post(70)
    first = rows.photo(post, b"synthetic a")
    second = rows.photo(post, b"synthetic b", number=1)
    last = max(first, second)  # deleted in key order

    with pytest.raises(KeyboardInterrupt):
        purge_old_posts(
            db_conn, Failing(storage.root, last, KeyboardInterrupt()), now=NOW
        )

    assert rows.ids("raw_posts") == {post}
    assert purge_old_posts(db_conn, storage, now=NOW).posts == 1


def test_batches_give_the_same_result_as_one_pass(db_conn, rows, storage):
    shared_product, old_product = rows.product(), rows.product()
    posts = [rows.post(61 + number) for number in range(5)]
    for number, post in enumerate(posts):
        rows.offer(post, product=old_product, embedded=True)
        rows.photo(post, f"synthetic {number}".encode())
    shared = rows.photo(posts[0], b"same picture", number=1)
    rows.photo(posts[4], b"same picture", number=1)
    recent = rows.post(1)
    rows.offer(posts[1], product=shared_product, item_no=1)
    rows.offer(recent, product=shared_product)
    counted = purge_old_posts(db_conn, storage, now=NOW, dry_run=True, batch=2)

    result = purge_old_posts(db_conn, storage, now=NOW, batch=2)

    assert result == counted
    assert (result.posts, result.offers, result.photos, result.files) == (5, 6, 7, 6)
    assert (result.products_deleted, result.products_reset) == (1, 1)
    assert rows.ids("raw_posts") == {recent} and not storage.exists(shared)


def test_finished_batches_stay_done_after_an_interruption(db_conn, rows, storage):
    first, second = rows.post(80), rows.post(70)
    rows.photo(first, b"synthetic a")
    last = rows.photo(second, b"synthetic b")

    with pytest.raises(KeyboardInterrupt):
        purge_old_posts(
            db_conn, Failing(storage.root, last, KeyboardInterrupt()), now=NOW, batch=1
        )

    assert rows.ids("raw_posts") == {second}


def test_a_stuck_post_does_not_stop_the_next_batches(db_conn, rows, storage):
    stuck, other = rows.post(80), rows.post(70)
    bad = rows.photo(stuck, b"synthetic a")
    rows.photo(other, b"synthetic b")

    result = purge_old_posts(
        db_conn, Failing(storage.root, bad, PermissionError("in use")), now=NOW, batch=1
    )

    assert (result.posts, len(result.failures)) == (1, 1)
    assert rows.ids("raw_posts") == {stuck}


@pytest.fixture
def settings(monkeypatch, test_database):
    from lguitou_api import config

    monkeypatch.setattr(config, "database_url", lambda: test_database)


def test_the_command_prints_counts_only(rows, tmp_path, settings, capsys):
    old_keys, *_ = _old_and_new(rows)

    assert retention.main(["--data-dir", str(tmp_path), "--dry-run"]) == 0
    dry = capsys.readouterr().out
    assert dry.splitlines() == [
        "retention: posts=1 offers=2 photos=2 embeddings=2 files=2 "
        "products_deleted=0 products_reset=0 failed=0 (dry-run)",
        "retention: accounts searches=0 otp_codes=0 sessions=0 trial_claims=0 "
        "events=0 (dry-run)",
    ]
    assert len(rows.ids("raw_posts")) == 2

    assert retention.main(["--data-dir", str(tmp_path)]) == 0
    assert "(dry-run)" not in capsys.readouterr().out
    assert len(rows.ids("raw_posts")) == 1
    assert not any(rows.storage.exists(key) for key in old_keys)


def test_what_is_kept_about_people_expires(db_conn):
    user = db_conn.execute(
        "INSERT INTO users (email) VALUES ('a@example.test') RETURNING id"
    ).fetchone()[0]
    for age in ("364 days", "366 days"):
        db_conn.execute(
            "INSERT INTO searches (user_id, kind, query_text, best_tier, created_at) "
            "VALUES (%s, 'name', 'sac', 5, now() - %s::interval)",
            (user, age),
        )
    for number, age in enumerate(("2 hours", "2 days")):
        db_conn.execute(
            "INSERT INTO otp_codes (email, code_mac, created_at, expires_at) "
            "VALUES ('a@example.test', %s, now() - %s::interval, now())",
            ("0" * 64, age),
        )
    # Live, expired long ago, revoked long ago, revoked just now.
    for number, (expires, revoked) in enumerate(
        (("30 days", None), ("-2 days", None), ("30 days", "2 days"),
         ("30 days", "1 hour"))
    ):
        db_conn.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at, revoked_at) "
            "VALUES (%s, %s, now() + %s::interval, now() - %s::interval)",
            (str(number) * 64, user, expires, revoked),
        )

    for age in ("89 days", "91 days"):
        db_conn.execute(
            "INSERT INTO trial_claims (email_mac, device_hash, claimed_at) "
            "VALUES (%s, %s, now() - %s::interval)",
            ("0" * 64, "1" * 64, age),
        )

    for age in ("89 days", "91 days"):
        db_conn.execute(
            "INSERT INTO events (user_id, name, created_at) "
            "VALUES (%s, 'plan_view', now() - %s::interval)",
            (user, age),
        )

    counted = retention.purge_account_data(db_conn, dry_run=True)
    assert counted == {
        "searches": 1, "otp_codes": 1, "sessions": 2, "trial_claims": 1,
        "events": 1,
    }
    assert retention.purge_account_data(db_conn) == counted
    assert retention.purge_account_data(db_conn) == dict.fromkeys(counted, 0)
    kept = db_conn.execute(
        "SELECT token_hash FROM sessions ORDER BY token_hash"
    ).fetchall()
    assert [row[0][0] for row in kept] == ["0", "3"]


def test_events_days_comes_from_the_environment(monkeypatch):
    monkeypatch.delenv("EVENTS_RETENTION_DAYS", raising=False)
    assert retention.events_days() == 90
    for value, expected in (("30", 30), ("0", 90), ("-5", 90), ("abc", 90), ("", 90)):
        monkeypatch.setenv("EVENTS_RETENTION_DAYS", value)
        assert retention.events_days() == expected


def test_the_command_waits_for_the_collector(db_conn, rows, tmp_path, settings, capsys):
    rows.post(70)
    assert db.try_run_lock(db_conn)

    assert retention.main(["--data-dir", str(tmp_path)]) == 1
    assert "in progress" in capsys.readouterr().err
    assert len(rows.ids("raw_posts")) == 1


def test_a_collector_run_deletes_old_posts_first(
    db_conn, rows, tmp_path, settings, fetcher, capsys
):
    rows.post(70)
    # No active channel: the run reads nothing, and still deletes.
    db_conn.execute("UPDATE channels SET status = 'paused'")

    ingest_main(["--data-dir", str(tmp_path)], fetcher=fetcher)

    assert "older than 60 days, deleted posts=1" in capsys.readouterr().out
    assert rows.ids("raw_posts") == set()
