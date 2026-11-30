"""Integration tests: runner, seed and the rules the database enforces.

Skipped only when there is no database to test against (see conftest.py).
"""

import threading
from datetime import date, timedelta

import psycopg
import pytest
from psycopg import errors

from lguitou_api.db import migrate as migrations
from lguitou_api.db.seed import SEED, seed

HASH_A = "a" * 64
HASH_B = "b" * 64
FROZEN = errors.IntegrityConstraintViolation


def one(conn, query, params=None):
    return conn.execute(query, params).fetchone()[0]


def count(conn, table):
    return one(conn, f"SELECT count(*) FROM {table}")


def new_channel(conn, username="test_channel", status="active"):
    return one(
        conn,
        "INSERT INTO channels (username, status) VALUES (%s, %s) RETURNING id",
        (username, status),
    )


def new_post(conn, channel_id, message_id=10, album=()):
    return one(
        conn,
        "INSERT INTO raw_posts (channel_id, tg_message_id, album_message_ids, "
        "posted_at, content_hash) "
        "VALUES (%s, %s, %s::bigint[], now(), %s) RETURNING id",
        (channel_id, message_id, list(album), HASH_A),
    )


def new_offer(conn, post_id, channel_id, price=None, item_no=0, title_norm=None):
    return one(
        conn,
        "INSERT INTO offers (raw_post_id, channel_id, item_no, price_dzd, "
        "title_norm, posted_at) VALUES (%s, %s, %s, %s, %s, now()) RETURNING id",
        (post_id, channel_id, item_no, price, title_norm),
    )


def new_user(conn, email="seller@example.test"):
    return one(conn, "INSERT INTO users (email) VALUES (%s) RETURNING id", (email,))


def new_subscription(conn, user_id, plan="pro", days=30, **overrides):
    values = {
        "owner_user_id": user_id,
        "plan_code": plan,
        "entitlements_id": one(
            conn, "SELECT id FROM plan_entitlements WHERE plan_code = %s", (plan,)
        ),
        "accounts": 3 if plan == "business" else 1,
        "source": "paid",
        "price_id": None,
        "duration_days": days,
    }
    row = conn.execute(
        "SELECT id FROM plan_prices WHERE plan_code = %s AND duration_days = %s",
        (plan, days),
    ).fetchone()
    values["price_id"] = row[0] if row else None
    values.update(overrides)
    columns = ", ".join(values)
    placeholders = ", ".join(f"%({column})s" for column in values)
    return one(
        conn,
        f"INSERT INTO subscriptions ({columns}) VALUES ({placeholders}) RETURNING id",
        values,
    )


# Migration runner


def test_migrations_apply_once(empty_db):
    first = migrations.migrate(empty_db)
    second = migrations.migrate(empty_db)

    assert first == migrations.load_migrations()
    assert second == []
    assert count(empty_db, "schema_migrations") == len(first)


def test_failed_file_leaves_nothing_behind(empty_db):
    good = migrations.Migration(1, "good", "CREATE TABLE kept (id integer);")
    bad = migrations.Migration(
        2, "bad", "CREATE TABLE half (id integer);\nSELECT * FROM missing_table;"
    )

    with pytest.raises(errors.UndefinedTable):
        migrations.migrate(empty_db, [good, bad])

    assert one(empty_db, "SELECT to_regclass('kept') IS NOT NULL")
    assert one(empty_db, "SELECT to_regclass('half') IS NULL")
    assert one(empty_db, "SELECT max(version) FROM schema_migrations") == 1
    # The lock was released: a corrected run goes through.
    fixed = migrations.Migration(2, "bad", "CREATE TABLE half (id integer);")
    assert migrations.migrate(empty_db, [good, fixed]) == [fixed]


def test_concurrent_run_waits_for_the_lock(empty_db, connect):
    other = connect()
    results = []
    empty_db.execute(
        "SELECT pg_advisory_lock(%s)", (migrations.ADVISORY_LOCK_KEY,)
    )
    runner = threading.Thread(
        target=lambda: results.append(migrations.migrate(other)), daemon=True
    )
    runner.start()
    runner.join(timeout=1)
    waited = runner.is_alive()
    empty_db.execute(
        "SELECT pg_advisory_unlock(%s)", (migrations.ADVISORY_LOCK_KEY,)
    )
    runner.join(timeout=30)

    assert waited
    assert not runner.is_alive()
    assert results == [migrations.load_migrations()]


def test_runner_requires_autocommit(test_database):
    with psycopg.connect(test_database) as conn:
        with pytest.raises(migrations.MigrationError, match="autocommit"):
            migrations.migrate(conn)


# Seed


def test_seed_is_idempotent(db):
    assert seed(db) == 0
    for table, _key, rows in SEED:
        assert count(db, table) == len(rows)


def test_seed_invents_no_catalog_data(db):
    for table in ("channels", "wholesalers", "raw_posts", "offers", "products"):
        assert count(db, table) == 0


def test_seed_never_overwrites_database_values(db):
    db.execute("UPDATE burst_limits SET max_hits = 99")

    seed(db)

    assert one(db, "SELECT min(max_hits) FROM burst_limits") == 99


# Collected data


def test_post_is_unique_per_channel_and_message(db):
    channel = new_channel(db)
    new_post(db, channel)

    with pytest.raises(errors.UniqueViolation):
        new_post(db, channel)


def test_edited_post_upsert_resets_processing_only_on_change(db):
    channel = new_channel(db)
    post = new_post(db, channel)
    db.execute("UPDATE raw_posts SET status = 'processed' WHERE id = %s", (post,))
    upsert = (
        "INSERT INTO raw_posts (channel_id, tg_message_id, posted_at, content_hash) "
        "VALUES (%s, 10, now(), %s) "
        "ON CONFLICT (channel_id, tg_message_id) DO UPDATE "
        "SET content_hash = EXCLUDED.content_hash, status = 'pending' "
        "WHERE raw_posts.content_hash IS DISTINCT FROM EXCLUDED.content_hash"
    )

    assert db.execute(upsert, (channel, HASH_A)).rowcount == 0
    assert one(db, "SELECT status FROM raw_posts") == "processed"
    assert db.execute(upsert, (channel, HASH_B)).rowcount == 1
    assert one(db, "SELECT status FROM raw_posts") == "pending"
    assert count(db, "raw_posts") == 1


def test_album_is_keyed_on_its_lowest_message_id(db):
    channel = new_channel(db)

    new_post(db, channel, message_id=20, album=(20, 21, 22))
    with pytest.raises(errors.CheckViolation):
        new_post(db, channel, message_id=31, album=(30, 31))
    with pytest.raises(errors.CheckViolation):
        new_post(db, channel, message_id=40, album=(41, 42))


def test_removed_channel_cannot_be_collected(db):
    channel = new_channel(db, status="removed")

    with pytest.raises(FROZEN):
        new_post(db, channel)


@pytest.mark.parametrize(
    "username", ["+AbCdInvite", "Upper_Case", "https://t.me/x", "ab"]
)
def test_only_public_lowercase_usernames(db, username):
    with pytest.raises(errors.CheckViolation):
        new_channel(db, username=username)


def test_price_is_positive_or_unknown(db):
    channel = new_channel(db)
    post = new_post(db, channel)

    new_offer(db, post, channel, price=None)
    with pytest.raises(errors.CheckViolation):
        new_offer(db, post, channel, price=0, item_no=1)


def test_offer_channel_must_match_its_post(db):
    channel = new_channel(db)
    other = new_channel(db, username="other_channel")
    post = new_post(db, channel)

    with pytest.raises(errors.ForeignKeyViolation):
        new_offer(db, post, other)


def test_image_belongs_to_an_offer_of_the_same_post(db):
    channel = new_channel(db)
    post = new_post(db, channel)
    other_post = new_post(db, channel, message_id=11)
    offer = new_offer(db, post, channel)
    other_offer = new_offer(db, other_post, channel)
    image = one(
        db,
        "INSERT INTO offer_images (raw_post_id, image_no, tg_message_id) "
        "VALUES (%s, 0, 10) RETURNING id",
        (post,),
    )
    link = "UPDATE offer_images SET offer_id = %s WHERE id = %s"

    with pytest.raises(errors.ForeignKeyViolation):
        db.execute(link, (other_offer, image))
    db.execute(link, (offer, image))
    db.execute("DELETE FROM offers WHERE id = %s", (offer,))
    assert one(db, "SELECT offer_id FROM offer_images") is None

    db.execute(link, (new_offer(db, post, channel), image))
    db.execute("DELETE FROM channels WHERE id = %s", (channel,))
    for table in ("raw_posts", "offers", "offer_images"):
        assert count(db, table) == 0


def test_search_columns_and_embeddings_work(db):
    channel = new_channel(db)
    post = new_post(db, channel)
    new_offer(db, post, channel, title_norm="شنطه sac")
    vector = "[" + ",".join(["1"] + ["0"] * 511) + "]"
    db.execute(
        "INSERT INTO offer_images (raw_post_id, image_no, tg_message_id, phash, "
        "clip_emb) VALUES (%s, 0, 10, %s::bit(64), %s::halfvec)",
        (post, "10" * 32, vector),
    )

    assert one(
        db,
        "SELECT count(*) FROM offers "
        "WHERE search_tsv @@ plainto_tsquery('simple', %s)",
        ("شنطه",),
    ) == 1
    # Fails if the database locale makes pg_trgm ignore Arabic letters.
    assert one(db, "SELECT similarity(%s, %s) > 0", ("شنطه", "شنطه جلد"))
    assert one(db, "SELECT clip_emb <=> %s::halfvec FROM offer_images", (vector,)) == 0
    # Every embedding column is half precision, with its HNSW index.
    assert one(
        db,
        "SELECT count(*) FROM pg_indexes WHERE schemaname = 'public' "
        "AND indexdef LIKE '%%USING hnsw%%halfvec_cosine_ops%%'",
        (),
    ) == 3


# Plans and subscriptions


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE plan_entitlements SET photo_week = 1",
        "DELETE FROM plan_entitlements",
        "UPDATE plan_prices SET price_dzd = 1",
        "DELETE FROM plan_prices",
    ],
)
def test_plan_rows_are_immutable(db, statement):
    with pytest.raises(FROZEN):
        db.execute(statement)


def test_new_price_needs_fifteen_days_notice_even_if_backdated(db):
    insert = (
        "INSERT INTO plan_prices (plan_code, duration_days, version, price_dzd, "
        "announced_at, effective_from) "
        "VALUES ('pro', 30, 2, 1990, now() - interval '30 days', "
        "now() + make_interval(days => %s))"
    )

    with pytest.raises(errors.CheckViolation):
        db.execute(insert, (14,))
    db.execute(insert, (16,))


def test_no_yearly_price(db):
    with pytest.raises(errors.CheckViolation):
        db.execute(
            "INSERT INTO plan_prices (plan_code, duration_days, version, price_dzd, "
            "effective_from) VALUES ('pro', 365, 1, 9999, now())"
        )


@pytest.mark.parametrize("days", [30, 90])
def test_period_end_is_computed_from_activation(db, days):
    subscription = new_subscription(db, new_user(db), days=days)

    assert one(
        db,
        "SELECT ends_at - activated_at FROM subscriptions WHERE id = %s",
        (subscription,),
    ) == timedelta(days=days)


@pytest.mark.parametrize(
    "change",
    [
        "duration_days = 90",
        "starts_at = starts_at + interval '1 day'",
        "activated_at = activated_at - interval '1 day'",
        "source = 'grant', price_id = NULL",
    ],
)
def test_running_subscription_terms_are_frozen(db, change):
    new_subscription(db, new_user(db))

    with pytest.raises(FROZEN):
        db.execute(f"UPDATE subscriptions SET {change}")


def test_subscription_can_be_extended_but_not_shortened(db):
    new_subscription(db, new_user(db))

    db.execute("UPDATE subscriptions SET extension_days = 3")
    assert one(db, "SELECT ends_at - starts_at FROM subscriptions") == timedelta(days=33)
    with pytest.raises(FROZEN):
        db.execute("UPDATE subscriptions SET extension_days = 0")
    # A hand-written end date is recomputed, never kept.
    db.execute("UPDATE subscriptions SET ends_at = starts_at")
    assert one(db, "SELECT ends_at - starts_at FROM subscriptions") == timedelta(days=33)


def test_cancellation_is_final(db):
    new_subscription(db, new_user(db))
    db.execute("UPDATE subscriptions SET cancelled_at = now()")

    with pytest.raises(FROZEN):
        db.execute("UPDATE subscriptions SET cancelled_at = NULL")


def test_new_limits_do_not_reach_a_running_subscription(db):
    new_subscription(db, new_user(db))
    db.execute(
        "CREATE TEMP TABLE draft AS "
        "SELECT * FROM plan_entitlements WHERE plan_code = 'pro'"
    )
    db.execute(
        "UPDATE draft SET version = 2, photo_week = 1, "
        "effective_from = now() + interval '20 days'"
    )
    # The copied id is ignored: the identity column generates a new one.
    db.execute("INSERT INTO plan_entitlements OVERRIDING USER VALUE SELECT * FROM draft")

    assert count(db, "plan_entitlements") == 5
    assert one(
        db,
        "SELECT e.photo_week FROM subscriptions s "
        "JOIN plan_entitlements e ON e.id = s.entitlements_id",
    ) == 700


@pytest.mark.parametrize(
    ("overrides", "error"),
    [
        ({"plan_code": "free", "source": "grant", "price_id": None}, errors.CheckViolation),
        ({"price_id": None}, errors.CheckViolation),
        ({"source": "grant"}, errors.CheckViolation),
        ({"accounts": 3}, errors.ForeignKeyViolation),
        ({"plan_code": "debutant"}, errors.ForeignKeyViolation),
    ],
)
def test_inconsistent_subscriptions_are_refused(db, overrides, error):
    user = new_user(db)

    with pytest.raises(error):
        new_subscription(db, user, **overrides)


@pytest.mark.parametrize(("plan", "seats"), [("pro", 1), ("business", 3)])
def test_seats_are_capped_by_the_plan(db, plan, seats):
    users = [new_user(db, f"seat{n}@example.test") for n in range(seats + 1)]
    subscription = new_subscription(db, users[0], plan=plan)
    add = (
        "INSERT INTO subscription_members (subscription_id, seat_no, accounts, user_id) "
        "VALUES (%s, %s, %s, %s)"
    )
    for seat in range(1, seats + 1):
        db.execute(add, (subscription, seat, seats, users[seat - 1]))

    with pytest.raises(errors.CheckViolation):
        db.execute(add, (subscription, seats + 1, seats, users[seats]))
    # Claiming a bigger plan than was bought does not work either.
    with pytest.raises(errors.ForeignKeyViolation):
        db.execute(add, (subscription, seats + 1, seats + 1, users[seats]))


# Quotas, searches and privacy


def new_counter(conn, user_id, week_start=date(2026, 11, 29), week_count=0):
    conn.execute(
        "INSERT INTO usage_counters (user_id, kind, week_start, week_count, "
        "period_start) VALUES (%s, 'photo', %s, %s, now())",
        (user_id, week_start, week_count),
    )


def test_one_counter_per_account_and_kind(db):
    user = new_user(db)
    new_counter(db, user)

    with pytest.raises(errors.UniqueViolation):
        new_counter(db, user)


@pytest.mark.parametrize(
    "values",
    [{"week_start": date(2026, 11, 28)}, {"week_count": -1}],
)
def test_counter_week_starts_sunday_and_is_never_negative(db, values):
    user = new_user(db)

    with pytest.raises(errors.CheckViolation):
        new_counter(db, user, **values)


def test_search_without_results_is_never_counted(db):
    with pytest.raises(errors.CheckViolation):
        db.execute(
            "INSERT INTO searches (kind, best_tier, results_count, counted) "
            "VALUES ('photo', 5, 0, true)"
        )


def test_account_needs_an_identity(db):
    with pytest.raises(errors.CheckViolation):
        db.execute("INSERT INTO users (locale) VALUES ('ar')")


def test_account_deletion_erases_personal_rows(db):
    owner = new_user(db, "owner@example.test")
    member = new_user(db, "member@example.test")
    device = one(
        db,
        "INSERT INTO devices (user_id, device_hash) VALUES (%s, %s) RETURNING id",
        (owner, HASH_A),
    )
    db.execute(
        "INSERT INTO searches (user_id, device_id, kind, query_text, best_tier) "
        "VALUES (%s, %s, 'name', 'sac', 5)",
        (owner, device),
    )
    new_counter(db, owner)
    subscription = new_subscription(db, owner, plan="business")
    for seat, user in enumerate((owner, member), start=1):
        db.execute(
            "INSERT INTO subscription_members VALUES (%s, %s, 3, %s)",
            (subscription, seat, user),
        )

    db.execute("DELETE FROM users WHERE id = %s", (owner,))

    for table in ("devices", "searches", "usage_counters"):
        assert count(db, table) == 0
    # The other seat keeps what was paid for; the buyer is no longer linked.
    assert one(db, "SELECT owner_user_id FROM subscriptions") is None
    assert one(db, "SELECT user_id FROM subscription_members") == member
