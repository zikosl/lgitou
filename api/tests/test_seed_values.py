"""Seed values against the recorded decisions. No database needed."""

import pytest

from lguitou_api.db import seed

ENTITLEMENTS = {row["plan_code"]: row for row in seed.ENTITLEMENTS}


# Decision 0003: photo week, photo month, name week, name month.
@pytest.mark.parametrize(
    ("plan", "quotas"),
    [
        ("free", (20, 50, 40, 100)),
        ("debutant", (150, 400, 500, 1200)),
        ("pro", (700, 2000, 2000, 5000)),
        ("business", (1400, 4000, 4000, 10000)),
    ],
)
def test_quotas_match_decision_0003(plan, quotas):
    row = ENTITLEMENTS[plan]

    assert (
        row["photo_week"],
        row["photo_month"],
        row["name_week"],
        row["name_month"],
    ) == quotas


def test_prices_match_decision_0001():
    prices = {
        (row["plan_code"], row["duration_days"]): row["price_dzd"] for row in seed.PRICES
    }

    assert prices == {
        ("debutant", 30): 990,
        ("debutant", 90): 2590,
        ("pro", 30): 1490,
        ("pro", 90): 3890,
        ("business", 30): 3900,
        ("business", 90): 9990,
    }


def test_there_are_four_plans_each_with_one_first_version():
    codes = [row["code"] for row in seed.PLANS]

    assert codes == ["free", "debutant", "pro", "business"]
    assert [row["plan_code"] for row in seed.ENTITLEMENTS] == codes
    assert {row["version"] for row in seed.ENTITLEMENTS + seed.PRICES} == {1}


@pytest.mark.parametrize(
    ("column", "values"),
    [
        ("accounts", (1, 1, 1, 3)),
        ("offers_per_search", (3, None, None, None)),
        ("comparison", (False, True, True, True)),
        ("similar_products", (False, False, True, True)),
        ("price_history_days", (0, 0, 90, None)),
        ("arrived_today_feed", ("preview", "daily", "live", "live")),
        ("arrived_today_limit", (10, None, None, None)),
        ("arrived_today_filters", (False, False, True, True)),
        ("alerts_max", (1, 3, 20, 100)),
        ("saved_max", (10, 50, 500, 500)),
        ("devices_max", (1, 1, 2, 2)),
        ("active_sessions_max", (1, 1, 1, 1)),
        ("device_swaps_week", (1, 1, 1, 1)),
        ("csv_export", (False, False, False, True)),
        ("priority_support", (False, False, False, True)),
        ("trial_days", (7, 0, 0, 0)),
    ],
)
def test_features_match_the_pricing_page(column, values):
    plans = ("free", "debutant", "pro", "business")

    assert tuple(ENTITLEMENTS[plan][column] for plan in plans) == values


def test_burst_limits_match_decision_0003():
    limits = {
        (row["subject"], row["kind"], row["window_seconds"]): row["max_hits"]
        for row in seed.BURST_LIMITS
    }

    assert limits == {
        ("account", "photo", 60): 10,
        ("account", "photo", 3600): 120,
        ("account", "name", 60): 30,
        ("account", "name", 3600): 300,
        ("ip", "any", 60): 60,
        ("ip", "any", 3600): 600,
    }


def test_seed_contains_reference_data_only():
    """No channel, wholesaler or offer is ever invented."""
    assert [table for table, _key, _rows in seed.SEED] == [
        "categories",
        "plans",
        "plan_entitlements",
        "plan_prices",
        "burst_limits",
        "synonyms",
    ]
