"""From closest photos to the result page: product groups in tiers.

Tiers (docs/search.md): 1 same product, 2 very close, 3 similar, 4 same
category, 5 nothing found. Offer rules (docs/review/package-final.md, section 4):
cheapest first per piece when the number of pieces is known, then the other
priced offers, then the ones without a price. Offers older than 30 days appear
only when nothing newer is found, and never beyond 60 days.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from enum import IntEnum

import psycopg

from lguitou_api.search import settings
from lguitou_api.search.nearest import ImageHit


class Tier(IntEnum):
    SAME_PRODUCT = 1
    VERY_CLOSE = 2
    SIMILAR = 3
    SAME_CATEGORY = 4
    NOT_FOUND = 5


@dataclass(frozen=True)
class Offer:
    id: int
    product_id: int | None
    channel_id: int
    # The contact of the wholesaler is never hidden (decision 0001).
    channel: str
    post_url: str
    wholesaler: str | None
    verified: bool
    title: str | None
    price_dzd: Decimal | None
    price_unit: str | None
    units_per_price: int | None
    min_qty: int | None
    # What min_qty counts, None when the post does not say.
    min_qty_unit: str | None
    variants: dict
    wilaya_code: int | None
    contact_phone: str | None
    contact_handle: str | None
    posted_at: datetime
    age_days: int
    image_key: str | None
    # One per wholesaler, or per channel when the wholesaler is unknown.
    seller_key: int

    @property
    def old(self) -> bool:
        return self.age_days >= settings.FRESH_DAYS

    @property
    def piece_price(self) -> Decimal | None:
        """Price of one piece, None when the post does not allow to know it."""
        if self.price_dzd is None:
            return None
        if self.price_unit == "piece":
            return self.price_dzd
        # A price per kilo or metre is not a price per piece.
        if self.price_unit in ("kg", "meter"):
            return None
        pieces = self.units_per_price
        if pieces is None and self.price_unit == "dozen":
            pieces = settings.DOZEN
        return None if pieces is None else self.price_dzd / pieces


@dataclass(frozen=True)
class Group:
    tier: Tier
    # None: the offer is not grouped yet.
    product_id: int | None
    # Best photo similarity, None in a category listing.
    similarity: float | None
    # Cheapest first.
    offers: tuple[Offer, ...]
    # Order inside a tier, higher first: similarity or fused text score.
    score: float = 0.0

    def with_offers(self, offers: tuple[Offer, ...]) -> "Group":
        return replace(self, offers=offers)

    @property
    def sellers(self) -> int:
        return len({offer.seller_key for offer in self.offers})


@dataclass(frozen=True)
class Results:
    best_tier: Tier
    groups: tuple[Group, ...] = ()
    # Only offers older than 30 days were found: such a search is not counted.
    only_old: bool = False
    # Category listed at tier 4.
    category: str | None = None
    # Close and similar products found but not part of this plan (photo search).
    similar_hidden: int = 0


def tier_of(
    similarity: float,
    phash_distance: int | None,
    thresholds: settings.Thresholds = settings.DEFAULT_THRESHOLDS,
) -> Tier | None:
    """Tier of one photo, None when it is not similar enough to be shown."""
    if phash_distance is not None and phash_distance <= thresholds.phash_max_distance:
        return Tier.SAME_PRODUCT
    if similarity >= thresholds.same_product:
        return Tier.SAME_PRODUCT
    if similarity >= thresholds.very_close:
        return Tier.VERY_CLOSE
    if similarity >= thresholds.similar:
        return Tier.SIMILAR
    return None


def cheapest_first(offers: Sequence[Offer]) -> tuple[Offer, ...]:
    def key(offer: Offer):
        piece = offer.piece_price
        if piece is not None:
            rank, price = 0, piece
        elif offer.price_dzd is not None:
            rank, price = 1, offer.price_dzd
        else:
            rank, price = 2, Decimal(0)
        return rank, price, -offer.posted_at.timestamp(), offer.id

    return tuple(sorted(offers, key=key))


def latest_per_channel(offers: Sequence[Offer]) -> list[Offer]:
    """In one product, a channel's older publications give way to its latest one.

    Offers of that latest post all stay: they are different items.
    """
    latest: dict[int, tuple] = {}
    for offer in offers:
        seen = (offer.posted_at, offer.post_url)
        latest[offer.channel_id] = max(latest.get(offer.channel_id, seen), seen)
    return [o for o in offers if (o.posted_at, o.post_url) == latest[o.channel_id]]


_VISIBLE = """
    o.status = 'active' AND c.status = ANY (%(statuses)s)
    AND o.posted_at
        > coalesce(%(as_of)s::timestamptz, now()) - make_interval(days => %(max_age)s)
"""

_OFFERS = f"""
    SELECT o.id, o.product_id, o.channel_id, c.username,
        'https://t.me/' || c.username || '/' || p.tg_message_id,
        w.display_name, coalesce(w.verified, false), o.title, o.price_dzd,
        o.price_unit, o.units_per_price, o.min_qty, o.min_qty_unit, o.variants,
        coalesce(o.wilaya_code, c.wilaya_code), o.contact_phone, o.contact_handle,
        o.posted_at,
        greatest(0, floor(extract(epoch FROM
            coalesce(%(as_of)s::timestamptz, now()) - o.posted_at) / 86400))::int,
        (SELECT i.storage_key FROM offer_images i
            WHERE i.offer_id = o.id AND i.storage_key IS NOT NULL
            ORDER BY i.image_no LIMIT 1),
        coalesce(w.id, -c.id)
    FROM offers o
    JOIN raw_posts p ON p.id = o.raw_post_id
    JOIN channels c ON c.id = o.channel_id
    LEFT JOIN wholesalers w ON w.id = c.wholesaler_id
    WHERE {_VISIBLE}
"""

_BY_PRODUCT_OR_ID = _OFFERS + """
    AND (o.product_id = ANY (%(products)s) OR o.id = ANY (%(offers)s))
"""

_BY_CATEGORY = _OFFERS + """
    AND coalesce(o.category_id, c.category_id)
        = (SELECT id FROM categories WHERE slug = %(category)s)
    ORDER BY o.posted_at DESC, o.id DESC
    LIMIT %(limit)s
"""


def _visible_values(as_of: datetime | None = None) -> dict:
    return {
        "statuses": list(settings.VISIBLE_CHANNEL_STATUSES),
        "max_age": settings.MAX_AGE_DAYS,
        "as_of": as_of,
    }


def fetch_offers(
    conn: psycopg.Connection,
    products: Sequence[int] = (),
    offers: Sequence[int] = (),
    as_of: datetime | None = None,
) -> list[Offer]:
    """Visible offers of these products, plus these offers."""
    values = {
        **_visible_values(as_of),
        "products": list(products),
        "offers": list(offers),
    }
    return [Offer(*row) for row in conn.execute(_BY_PRODUCT_OR_ID, values)]


def _fresh_or_flagged(groups: list[Group]) -> tuple[list[Group], bool]:
    """Drop old offers as soon as anything newer was found. (groups, only old)."""
    if not any(not offer.old for group in groups for offer in group.offers):
        return groups, bool(groups)
    kept = []
    for group in groups:
        fresh = tuple(offer for offer in group.offers if not offer.old)
        if fresh:
            kept.append(replace(group, offers=fresh))
    return kept, False


def page(groups: list[Group], category: str | None = None) -> Results:
    """Sorted by tier, old offers handled, bounded."""
    groups, only_old = _fresh_or_flagged(groups)
    groups.sort(
        key=lambda g: (
            g.tier,
            -g.score,
            -max(o.posted_at.timestamp() for o in g.offers),
        )
    )
    groups = groups[: settings.MAX_GROUPS]
    if not groups:
        return Results(Tier.NOT_FOUND)
    return Results(groups[0].tier, tuple(groups), only_old, category)


def grouped(offers: Sequence[Offer]) -> dict[tuple, list[Offer]]:
    groups: dict[tuple, list[Offer]] = {}
    for offer in offers:
        key = (
            ("offer", offer.id)
            if offer.product_id is None
            else ("product", offer.product_id)
        )
        groups.setdefault(key, []).append(offer)
    return groups


def offer_page(
    conn: psycopg.Connection, offer_id: int
) -> tuple[Offer, tuple[Offer, ...]] | None:
    """One visible offer and the other offers of its product, cheapest first."""
    found = fetch_offers(conn, offers=[offer_id])
    if not found:
        return None
    offer = found[0]
    if offer.product_id is None:
        return offer, ()
    members = listed("product", fetch_offers(conn, products=[offer.product_id]))
    others = [other for other in members if other.id != offer.id]
    # Same rule as a search: old offers only when there is nothing newer.
    if any(not other.old for other in others):
        others = [other for other in others if not other.old]
    return offer, tuple(others)


def image_is_visible(conn: psycopg.Connection, storage_key: str) -> bool:
    """True when this photo belongs to an offer a user may see."""
    return conn.execute(
        f"""
        SELECT EXISTS (
            SELECT 1 FROM offer_images i
            JOIN offers o ON o.id = i.offer_id
            JOIN channels c ON c.id = o.channel_id
            WHERE i.storage_key = %(key)s AND {_VISIBLE}
        )
        """,
        {**_visible_values(), "key": storage_key},
    ).fetchone()[0]


def listed(kind: str, offers: Sequence[Offer]) -> tuple[Offer, ...]:
    if kind == "product" and settings.LATEST_PUBLICATION_PER_CHANNEL:
        offers = latest_per_channel(offers)
    return cheapest_first(offers)


def photo_results(
    conn: psycopg.Connection,
    hits: Sequence[ImageHit],
    category: str | None = None,
    thresholds: settings.Thresholds = settings.DEFAULT_THRESHOLDS,
    as_of: datetime | None = None,
    similar: bool = True,
) -> Results:
    """The result page of a photo search.

    ``hits`` come from nearest_images. ``category`` is the guess for the search
    photo, used only when no photo is similar enough. ``similar=False`` keeps the
    same product only (tier 1) and counts the close and similar ones left out.
    """
    # Several photos per offer: keep the best of each.
    best: dict[int, tuple[Tier, float]] = {}
    for hit in hits:
        tier = tier_of(hit.similarity, hit.phash_distance, thresholds)
        if tier is None:
            continue
        seen = best.get(hit.offer_id)
        if seen is None or (tier, -hit.similarity) < (seen[0], -seen[1]):
            best[hit.offer_id] = (tier, hit.similarity)

    if best:
        # The matched offers first, to learn their products; then whole products.
        matched = fetch_offers(conn, offers=list(best), as_of=as_of)
        products = sorted({o.product_id for o in matched if o.product_id is not None})
        groups = []
        for (kind, number), offers in grouped(
            fetch_offers(conn, products, list(best), as_of)
        ).items():
            scores = [best[o.id] for o in offers if o.id in best]
            # Every group holds at least one matched offer.
            tier, similarity = min(scores, key=lambda s: (s[0], -s[1]))
            groups.append(
                Group(
                    tier,
                    number if kind == "product" else None,
                    similarity,
                    listed(kind, offers),
                    similarity,
                )
            )
        found = page(groups)
        if not similar:
            # Counted as the plan that sees them would show them.
            hidden = sum(g.tier > Tier.SAME_PRODUCT for g in found.groups)
            exact = page([g for g in groups if g.tier == Tier.SAME_PRODUCT])
            return replace(exact, similar_hidden=hidden)
        if found.groups:
            return found

    # A category listing is a kind of similar products too.
    if not similar:
        return Results(Tier.NOT_FOUND)
    return category_results(conn, category, as_of)


def category_results(
    conn: psycopg.Connection, category: str | None, as_of: datetime | None = None
) -> Results:
    """Latest offers of a category (tier 4), or nothing found (tier 5)."""
    if category is None:
        return Results(Tier.NOT_FOUND)
    values = {
        **_visible_values(as_of),
        "category": category,
        "limit": settings.CATEGORY_OFFERS,
    }
    offers = [Offer(*row) for row in conn.execute(_BY_CATEGORY, values)]
    groups = [
        Group(
            Tier.SAME_CATEGORY,
            number if kind == "product" else None,
            None,
            listed(kind, members),
        )
        for (kind, number), members in grouped(offers).items()
    ]
    return page(groups, category)
