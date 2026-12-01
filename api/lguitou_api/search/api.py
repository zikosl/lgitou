"""HTTP endpoints of the search.

Searching needs an account (docs/decisions/0009, P3). What arrived today, an
offer, its photo and the report button do not.

A search photo is read into memory, turned into a hash and a vector, and
forgotten. It is sent as the raw request body: multipart uploads would be
written to a temporary file.
"""

import os
import threading
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from lguitou_api import reports
from lguitou_api.accounts.api import require_account, viewer_access
from lguitou_api.accounts.plans import EVERYTHING, Access
from lguitou_api.accounts.sessions import Account
from lguitou_api.config import REPO_ROOT
from lguitou_api.http import Database, connection, error as _error
from lguitou_api.search import gating, images, results, settings, text, today
from lguitou_api.search.category import CategoryGuesser
from lguitou_api.search.embed import Embedder, EmbedderUnavailable, load_embedder
from lguitou_api.search.nearest import nearest_images
from lguitou_api.storage import KEY, MEDIA_TYPES, Storage, storage_from_env

router = APIRouter()

# Short: a removed photo must disappear quickly.
IMAGE_CACHE = "public, max-age=3600"
MAX_PRICE_FILTER = 100_000_000


class OfferOut(BaseModel):
    id: int
    product_id: int | None
    title: str | None
    # null: no price published.
    price_dzd: float | None
    price_unit: str | None
    units_per_price: int | None
    piece_price_dzd: float | None
    min_qty: int | None
    min_qty_unit: str | None
    variants: dict[str, list[str]]
    wilaya_code: int | None
    posted_at: datetime
    age_days: int
    # Older than 30 days: to be confirmed with the wholesaler.
    old: bool
    # Source and contact, never paywalled (decision 0001).
    channel: str
    post_url: str
    wholesaler: str | None
    verified: bool
    contact_phones: list[str]
    contact_handle: str | None
    image_url: str | None


class GroupOut(BaseModel):
    # 1 same product, 2 very close, 3 similar, 4 same category.
    tier: int
    product_id: int | None
    similarity: float | None
    sellers: int
    offers: list[OfferOut]


class SearchOut(BaseModel):
    # 5: nothing found, groups is empty.
    best_tier: int
    category: str | None
    # Only old offers: such a search is never counted.
    only_old: bool
    offers_count: int
    groups: list[GroupOut]
    # Offers of these results that a paid plan would show too.
    more_offers: int = 0
    # Close and similar products found by a photo search, not part of the plan.
    similar_hidden: int = 0
    # False: the offers of a product come newest first, not cheapest first.
    cheapest_first: bool = True


class OfferPageOut(BaseModel):
    offer: OfferOut
    other_offers: list[OfferOut]
    # Other offers of the product, not shown without the comparison.
    more_offers: int = 0


class FeedGroupOut(BaseModel):
    product_id: int | None
    sellers: int
    offers: list[OfferOut]


class TodayOut(BaseModel):
    # Algiers date of the offers shown, null when the whole week is empty.
    day: date | None
    # False: nothing arrived today, ``day`` is an earlier one.
    is_today: bool
    total_groups: int
    total_offers: int
    groups: list[FeedGroupOut]
    # null on the last page.
    next_offset: int | None
    # True: the plan shows the first products only, total_groups says how many.
    limited: bool = False
    cheapest_first: bool = True


class ReportIn(BaseModel):
    reason: Literal["price", "sold_out", "wrong_info", "scam", "removal", "other"]
    note: Annotated[str, Field(max_length=reports.MAX_NOTE)] | None = None


class ReportOut(BaseModel):
    received: bool


def offer_out(offer: results.Offer) -> OfferOut:
    piece = offer.piece_price
    return OfferOut(
        id=offer.id,
        product_id=offer.product_id,
        title=offer.title,
        price_dzd=None if offer.price_dzd is None else float(offer.price_dzd),
        price_unit=offer.price_unit,
        units_per_price=offer.units_per_price,
        piece_price_dzd=None if piece is None else round(float(piece), 2),
        min_qty=offer.min_qty,
        min_qty_unit=offer.min_qty_unit,
        variants=offer.variants,
        wilaya_code=offer.wilaya_code,
        posted_at=offer.posted_at,
        age_days=offer.age_days,
        old=offer.old,
        channel=offer.channel,
        post_url=offer.post_url,
        wholesaler=offer.wholesaler,
        verified=offer.verified,
        contact_phones=[p for p in (offer.contact_phone or "").split(", ") if p],
        contact_handle=offer.contact_handle,
        image_url=None if offer.image_key is None else f"/images/{offer.image_key}",
    )


def search_out(found: results.Results, access: Access = EVERYTHING) -> SearchOut:
    """The answer of a search, cut to what ``access`` shows."""
    found, more = gating.cut(found, access)
    groups = [
        GroupOut(
            tier=group.tier,
            product_id=group.product_id,
            similarity=None if group.similarity is None else round(group.similarity, 4),
            sellers=group.sellers,
            offers=[offer_out(offer) for offer in group.offers],
        )
        for group in found.groups
    ]
    return SearchOut(
        best_tier=found.best_tier,
        category=found.category,
        only_old=found.only_old,
        offers_count=sum(len(group.offers) for group in groups),
        groups=groups,
        more_offers=more,
        similar_hidden=found.similar_hidden,
        cheapest_first=access.comparison,
    )


# --- Dependencies (replaced in tests) -------------------------------------------


class PhotoEngine:
    def __init__(self, embedder: Embedder, guesser: CategoryGuesser | None = None):
        self.embedder = embedder
        self.guesser = guesser


_engine: PhotoEngine | None = None
_engine_lock = threading.Lock()


def photo_engine() -> PhotoEngine:
    """The model, loaded once on the first search."""
    global _engine
    with _engine_lock:
        if _engine is None:
            try:
                embedder = load_embedder()
                guesser = CategoryGuesser.from_embedder(embedder)
            except (EmbedderUnavailable, ImportError):
                # Nothing is kept: the next search tries again.
                raise _error(503, "photo_search_unavailable") from None
            _engine = PhotoEngine(embedder, guesser)
        return _engine


def images_dir() -> Path:
    return Path(os.environ.get("IMAGES_DIR") or REPO_ROOT / "data" / "images")


def image_storage(root: Annotated[Path, Depends(images_dir)]) -> Storage:
    return storage_from_env(root)


Searcher = Annotated[Account | None, Depends(require_account)]
Viewer = Annotated[Access, Depends(viewer_access)]


# --- Endpoints ------------------------------------------------------------------


async def _photo_bytes(request: Request) -> bytes:
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > images.MAX_FILE_BYTES:
        raise _error(413, "file_too_large")
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > images.MAX_FILE_BYTES:
            raise _error(413, "file_too_large")
    if not data:
        raise _error(400, "empty_file")
    return bytes(data)


def _crop_box(values: tuple[float | None, ...]) -> images.CropBox | None:
    if all(value is None for value in values):
        return None
    if any(value is None for value in values):
        raise images.CropError("a crop box needs left, top, width and height")
    return images.CropBox(*values)


def _log_search(
    conn: psycopg.Connection,
    account: Account | None,
    kind: str,
    query: str | None,
    category: str | None,
    found: SearchOut,
) -> None:
    """Statistics (zero results, categories). Nothing of a search photo."""
    conn.execute(
        "INSERT INTO searches (user_id, device_id, kind, query_text, category_id, "
        "best_tier, results_count) VALUES (%s, %s, %s, %s, "
        "(SELECT id FROM categories WHERE slug = %s), %s, %s)",
        (
            account.user_id if account else None,
            account.device_id if account else None,
            kind,
            query,
            category,
            found.best_tier,
            found.offers_count,
        ),
    )


def _search_photo(
    conn: psycopg.Connection,
    engine: PhotoEngine,
    data: bytes,
    crop: tuple[float | None, ...],
    account: Account | None,
    access: Access,
) -> SearchOut:
    try:
        image = images.load_image(data, _crop_box(crop))
    except images.CropError:
        raise _error(400, "bad_crop") from None
    except images.ImageError:
        raise _error(400, "bad_image") from None
    try:
        vector = engine.embedder.embed([image])[0]
    except EmbedderUnavailable:
        raise _error(503, "photo_search_unavailable") from None
    hits = nearest_images(conn, vector, images.phash_bits(image))
    category = engine.guesser.guess(vector) if engine.guesser else None
    found = search_out(
        results.photo_results(
            conn, hits, category, similar=access.similar_products
        ),
        access,
    )
    _log_search(conn, account, "photo", None, category, found)
    return found


@router.post(
    "/search/photo",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                kind: {"schema": {"type": "string", "format": "binary"}}
                for kind in MEDIA_TYPES.values()
            },
        }
    },
)
async def search_photo(
    request: Request,
    # First: nothing is read or loaded for a visitor without a session.
    account: Searcher,
    conn: Database,
    access: Viewer,
    engine: Annotated[PhotoEngine, Depends(photo_engine)],
    # Crop box as fractions (0..1) of the upright photo: all four or none.
    left: float | None = None,
    top: float | None = None,
    width: float | None = None,
    height: float | None = None,
) -> SearchOut:
    data = await _photo_bytes(request)
    return await run_in_threadpool(
        _search_photo, conn, engine, data, (left, top, width, height), account, access
    )


@router.get("/search/text")
def search_text(
    account: Searcher,
    conn: Database,
    access: Viewer,
    q: str = "",
    wilaya: Annotated[int | None, Query(ge=1, le=99)] = None,
    category: str | None = None,
    min_price: Annotated[Decimal | None, Query(ge=0, le=MAX_PRICE_FILTER)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0, le=MAX_PRICE_FILTER)] = None,
    # Posted in the last N days.
    days: int | None = None,
) -> SearchOut:
    """Search by name, in Arabic, French or Latin Darija."""
    query = " ".join(q.replace("\x00", " ").split())
    if not query or len(query) > settings.MAX_QUERY_LENGTH:
        raise _error(400, "bad_query")
    if days is not None and days not in settings.AGE_FILTERS:
        raise _error(400, "bad_filter")
    if category is not None and category not in settings.CATEGORY_PROMPTS:
        raise _error(400, "bad_filter")
    filters = text.Filters(wilaya, category, min_price, max_price, days)
    try:
        found = search_out(text.text_results(conn, query, filters), access)
    except text.EmptyQuery:
        raise _error(400, "bad_query") from None
    _log_search(conn, account, "name", query, category or found.category, found)
    return found


@router.get("/offers/{offer_id}")
def offer(offer_id: int, conn: Database, access: Viewer) -> OfferPageOut:
    """One offer, whole for everyone. The comparison depends on the plan."""
    # Beyond bigint, PostgreSQL would answer with an error.
    page = results.offer_page(conn, offer_id) if 0 < offer_id < 2**63 else None
    if page is None:
        raise _error(404, "offer_not_found")
    others = page[1] if access.comparison else ()
    return OfferPageOut(
        offer=offer_out(page[0]),
        other_offers=[offer_out(o) for o in others],
        more_offers=len(page[1]) - len(others),
    )


@router.get("/today")
def today_offers(
    conn: Database,
    access: Viewer,
    wilaya: Annotated[int | None, Query(ge=1, le=99)] = None,
    category: str | None = None,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=today.MAX_PAGE_SIZE)] = today.PAGE_SIZE,
) -> TodayOut:
    """Offers published today (Algiers time), grouped by product."""
    if category is not None and category not in settings.CATEGORY_PROMPTS:
        raise _error(400, "bad_filter")
    # Without them, filters would walk past the limit of the free feed.
    if not access.today_filters and (wilaya is not None or category is not None):
        raise _error(403, "plan_required")
    if access.today_limit is not None:
        if offset:
            raise _error(403, "plan_required")
        limit = min(limit, access.today_limit)
    feed = today.today_feed(
        conn,
        wilaya=wilaya,
        category=category,
        offset=offset,
        limit=limit,
        offers_per_product=None if access.comparison else access.offers_per_search,
    )
    limited = access.today_limit is not None and feed.next_offset is not None
    return TodayOut(
        day=feed.day,
        is_today=feed.is_today,
        total_groups=feed.total_groups,
        total_offers=feed.total_offers,
        groups=[
            FeedGroupOut(
                product_id=group.product_id,
                sellers=group.sellers,
                offers=[offer_out(offer) for offer in group.offers],
            )
            for group in feed.groups
        ],
        next_offset=None if limited else feed.next_offset,
        limited=limited,
        cheapest_first=access.comparison,
    )


def _json_only(request: Request) -> None:
    """A form of another site cannot send this content type without being allowed."""
    kind = request.headers.get("content-type", "").partition(";")[0]
    if kind.strip().lower() != "application/json":
        raise _error(415, "bad_content_type")


@router.post(
    "/offers/{offer_id}/report", status_code=201, dependencies=[Depends(_json_only)]
)
def report_offer(offer_id: int, report: ReportIn, conn: Database) -> ReportOut:
    """"Report this offer". Nothing is hidden until a person has read it."""
    found = (
        results.fetch_offers(conn, offers=[offer_id])
        if 0 < offer_id < 2**63
        else []
    )
    if not found:
        raise _error(404, "offer_not_found")
    offer = found[0]
    try:
        reports.add_report(
            conn, offer.id, offer.channel_id, offer.post_url,
            report.reason, report.note,
        )
    except reports.OfferNotFound:
        raise _error(404, "offer_not_found") from None
    except reports.TooManyReports:
        raise _error(429, "too_many_reports") from None
    return ReportOut(received=True)


@router.get("/images/{key:path}", response_class=Response)
def image(
    key: str, conn: Database, storage: Annotated[Storage, Depends(image_storage)]
) -> Response:
    if not KEY.fullmatch(key) or not results.image_is_visible(conn, key):
        raise _error(404, "image_not_found")
    try:
        data = storage.get(key)
    except FileNotFoundError:
        raise _error(404, "image_not_found") from None
    except OSError:
        raise _error(503, "storage_unavailable") from None
    return Response(
        data,
        media_type=MEDIA_TYPES[Path(key).suffix],
        headers={"Cache-Control": IMAGE_CACHE, "X-Content-Type-Options": "nosniff"},
    )
