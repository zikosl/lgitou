"""What arrived today: the offers published since midnight, Algiers time.

When nothing has arrived yet, the most recent day of the last week that has
offers is shown instead, and the answer says so: an older day is never presented
as today. Offers of one product are shown together, the newest product first.
"""

from dataclasses import dataclass
from datetime import date, datetime

import psycopg

from lguitou_api.search import gating, results

TIMEZONE = "Africa/Algiers"
# How far back the replacement day may be.
LOOK_BACK_DAYS = 7
PAGE_SIZE = 20
MAX_PAGE_SIZE = 50


@dataclass(frozen=True)
class FeedGroup:
    # None: the offer is not grouped yet.
    product_id: int | None
    # Cheapest first.
    offers: tuple[results.Offer, ...]

    @property
    def sellers(self) -> int:
        return len({offer.seller_key for offer in self.offers})


@dataclass(frozen=True)
class Feed:
    # The day shown, None when no offer arrived in the whole period.
    day: date | None
    is_today: bool
    # Products and offers of the day, whatever the page.
    total_groups: int
    total_offers: int
    groups: tuple[FeedGroup, ...]
    # None when this is the last page.
    next_offset: int | None


_NOW = "coalesce(%(as_of)s::timestamptz, now())"
_LOCAL_DAY = f"(o.posted_at AT TIME ZONE '{TIMEZONE}')::date"

_FILTERS = f"""
    AND o.posted_at <= {_NOW}
    AND (%(wilaya)s::int IS NULL
        OR coalesce(o.wilaya_code, c.wilaya_code) = %(wilaya)s::int)
    AND (%(category)s::text IS NULL OR coalesce(o.category_id, c.category_id)
        = (SELECT id FROM categories WHERE slug = %(category)s::text))
"""

_LAST_DAY = f"""
    SELECT max({_LOCAL_DAY}), ({_NOW} AT TIME ZONE '{TIMEZONE}')::date
    FROM offers o
    JOIN channels c ON c.id = o.channel_id
    WHERE {results._VISIBLE} {_FILTERS}
        AND {_LOCAL_DAY}
            > ({_NOW} AT TIME ZONE '{TIMEZONE}')::date - %(look_back)s::int
"""

# Midnight to midnight, local time, as a range the index on posted_at can use.
_OF_DAY = results._OFFERS + _FILTERS + f"""
    AND o.posted_at >= (%(day)s::date::timestamp AT TIME ZONE '{TIMEZONE}')
    AND o.posted_at < ((%(day)s::date + 1)::timestamp AT TIME ZONE '{TIMEZONE}')
"""


def today_feed(
    conn: psycopg.Connection,
    *,
    wilaya: int | None = None,
    category: str | None = None,
    offset: int = 0,
    limit: int = PAGE_SIZE,
    as_of: datetime | None = None,
    offers_per_product: int | None = None,
) -> Feed:
    """One page of the latest day. ``as_of`` is for tests.

    ``offers_per_product``: the newest ones only, newest first (plans without the
    comparison).
    """
    values = {
        **results._visible_values(as_of),
        "wilaya": wilaya,
        "category": category,
        "look_back": LOOK_BACK_DAYS,
    }
    day, today = conn.execute(_LAST_DAY, values).fetchone()
    if day is None:
        return Feed(None, False, 0, 0, (), None)
    offers = [
        results.Offer(*row) for row in conn.execute(_OF_DAY, {**values, "day": day})
    ]
    groups = [
        FeedGroup(
            number if kind == "product" else None, results.listed(kind, members)
        )
        for (kind, number), members in results.grouped(offers).items()
    ]
    groups.sort(
        key=lambda group: max((o.posted_at, o.id) for o in group.offers),
        reverse=True,
    )
    shown = tuple(groups[offset : offset + limit])
    if offers_per_product is not None:
        shown = tuple(
            FeedGroup(
                group.product_id,
                gating.newest_first(group.offers)[:offers_per_product],
            )
            for group in shown
        )
    end = offset + len(shown)
    return Feed(
        day,
        day == today,
        len(groups),
        sum(len(group.offers) for group in groups),
        shown,
        end if shown and end < len(groups) else None,
    )
