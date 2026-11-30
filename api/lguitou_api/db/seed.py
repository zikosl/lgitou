"""Initial reference data: categories, plans, limits, prices, burst thresholds,
search synonyms.

Run ``python -m lguitou_api.db.seed`` after the migrations.

The seed only inserts missing rows and never updates one. The application reads
limits and prices from the database; changing them later means inserting a new
version there (see migration 0004), not editing this file.

No channels, wholesalers or offers are seeded.

Sources: docs/decisions/0001-pricing.md (prices),
docs/decisions/0003-weekly-monthly-limits-no-guarantee.md (quotas, trial week,
burst thresholds), docs/review/package-final.md sections 3 and 7 (categories,
features).
"""

import sys
from datetime import datetime, timedelta, timezone

import psycopg
from psycopg import sql

from lguitou_api import config
from lguitou_api.search import synonyms

# Date of the decisions, midnight in Algiers (UTC+1, no daylight saving).
FIRST_VERSION_FROM = datetime(2026, 11, 29, tzinfo=timezone(timedelta(hours=1)))

CATEGORIES = tuple(
    {"slug": slug, "name_ar": name_ar, "name_fr": name_fr}
    for slug, name_ar, name_fr in (
        ("clothing", "لبسة", "Vêtements"),
        ("home-kitchen", "دار ومطبخ", "Maison et cuisine"),
        ("phone-accessories", "إكسسوارات تليفون", "Accessoires téléphone"),
        ("beauty", "تجميل", "Beauté"),
        ("kids", "أطفال", "Enfants"),
        ("other", "أخرى", "Autres"),
    )
)

PLANS = tuple(
    {"code": code, "sort_order": sort_order, "name_ar": name_ar, "name_fr": name_fr}
    for code, sort_order, name_ar, name_fr in (
        ("free", 0, "مجاني", "Gratuit"),
        ("debutant", 1, "بداية", "Débutant"),
        ("pro", 2, "برو", "Pro"),
        ("business", 3, "بزنس", "Business"),
    )
)

_ENTITLEMENT_COLUMNS = (
    # column, free, debutant, pro, business. None = no limit.
    ("accounts", 1, 1, 1, 3),
    ("photo_week", 20, 150, 700, 1400),
    ("photo_month", 50, 400, 2000, 4000),
    ("name_week", 40, 500, 2000, 4000),
    ("name_month", 100, 1200, 5000, 10000),
    ("offers_per_search", 3, None, None, None),
    ("comparison", False, True, True, True),
    ("similar_products", False, False, True, True),
    ("price_history_days", 0, 0, 90, None),
    ("arrived_today_feed", "preview", "daily", "live", "live"),
    ("arrived_today_limit", 10, None, None, None),
    ("arrived_today_filters", False, False, True, True),
    ("alerts_max", 1, 3, 20, 100),
    ("saved_max", 10, 50, 500, 500),
    ("devices_max", 1, 1, 2, 2),
    ("active_sessions_max", 1, 1, 1, 1),
    ("device_swaps_week", 1, 1, 1, 1),
    ("csv_export", False, False, False, True),
    ("priority_support", False, False, False, True),
    ("trial_days", 7, 0, 0, 0),
)

ENTITLEMENTS = tuple(
    {
        "plan_code": plan["code"],
        "version": 1,
        "effective_from": FIRST_VERSION_FROM,
        **{row[0]: row[1 + index] for row in _ENTITLEMENT_COLUMNS},
    }
    for index, plan in enumerate(PLANS)
)

PRICES = tuple(
    {
        "plan_code": plan_code,
        "duration_days": duration_days,
        "version": 1,
        "price_dzd": price_dzd,
        "effective_from": FIRST_VERSION_FROM,
    }
    for plan_code, duration_days, price_dzd in (
        ("debutant", 30, 990),
        ("debutant", 90, 2590),
        ("pro", 30, 1490),
        ("pro", 90, 3890),
        ("business", 30, 3900),
        ("business", 90, 9990),
    )
)

BURST_LIMITS = tuple(
    {
        "subject": subject,
        "kind": kind,
        "window_seconds": window_seconds,
        "max_hits": max_hits,
    }
    for subject, kind, window_seconds, max_hits in (
        ("account", "photo", 60, 10),
        ("account", "photo", 3600, 120),
        ("account", "name", 60, 30),
        ("account", "name", 3600, 300),
        ("ip", "any", 60, 60),
        ("ip", "any", 3600, 600),
    )
)

# (table, columns that identify an existing row, rows), in foreign key order.
SEED = (
    ("categories", ("slug",), CATEGORIES),
    ("plans", ("code",), PLANS),
    ("plan_entitlements", ("plan_code", "version"), ENTITLEMENTS),
    ("plan_prices", ("plan_code", "duration_days", "version"), PRICES),
    ("burst_limits", ("subject", "kind", "window_seconds"), BURST_LIMITS),
    ("synonyms", ("group_no", "term_norm"), synonyms.ROWS),
)


def _column_list(columns) -> sql.Composed:
    return sql.SQL(", ").join(sql.Identifier(column) for column in columns)


def seed(conn: psycopg.Connection) -> int:
    """Insert the missing rows in one transaction and return how many were added."""
    added = 0
    with conn.transaction():
        for table, key, rows in SEED:
            for row in rows:
                query = sql.SQL(
                    "INSERT INTO {} ({}) VALUES ({}) ON CONFLICT ({}) DO NOTHING"
                ).format(
                    sql.Identifier(table),
                    _column_list(row),
                    sql.SQL(", ").join(sql.Placeholder(column) for column in row),
                    _column_list(key),
                )
                added += conn.execute(query, row).rowcount
    return added


def main() -> int:
    try:
        with psycopg.connect(
            config.database_url(), autocommit=True, connect_timeout=10
        ) as conn:
            added = seed(conn)
    except (psycopg.Error, RuntimeError) as error:
        print(f"seed: {error}", file=sys.stderr)
        return 1

    print(f"seed: {added} rows added")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
