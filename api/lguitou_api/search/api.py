"""HTTP endpoints of the search.

Searching needs an account (docs/decisions/0009, P3). What arrived today, an
offer, its photo and the report button do not.

A search photo is read into memory, turned into a hash and a vector, and
forgotten. It is sent as the raw request body: multipart uploads would be
written to a temporary file.
"""

import os
import threading
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from lguitou_api import reports
from lguitou_api.accounts import alerts, quota, saved
from lguitou_api.accounts.api import (
    Counters,
    Settings,
    UsageOut,
    address_limit,
    check_burst,
    image_cap,
    report_cap,
    require_account,
    usage_out,
    viewer_access,
)
from lguitou_api.accounts.plans import (
    EVERYTHING,
    Access,
    Plan,
    access as plan_access,
    current_plan,
)
from lguitou_api.accounts.sessions import Account
from lguitou_api.accounts.settings import Settings as AuthSettings
from lguitou_api.config import REPO_ROOT
from lguitou_api.http import Database, connection, error as _error
from lguitou_api.limits import RedisLimiter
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
    # This search was counted in the limits of the plan.
    counted: bool = False
    # What is left after this search. null without accounts.
    usage: UsageOut | None = None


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


@dataclass(frozen=True)
class Searching:
    """One search that may run: who asks and what the plan allows."""

    kind: str
    # Both None without accounts: nothing is counted.
    account: Account | None
    plan: Plan | None
    access: Access


def _wall(plan: Plan, kind: str, used: quota.Usage) -> HTTPException:
    """A limit of the plan is reached. The client shows when searches come back."""
    return _error(
        403,
        f"quota_{used.exhausted or 'week'}",
        kind=kind,
        plan=plan.code,
        usage=usage_out(used).model_dump(mode="json"),
    )


def _may_search(
    kind: str,
    request: Request,
    conf: AuthSettings,
    conn: psycopg.Connection,
    counters: RedisLimiter,
    account: Account | None,
) -> Searching:
    """Before anything is computed: the hidden limits, then those of the plan."""
    if account is None:
        return Searching(kind, None, None, EVERYTHING)
    check_burst(request, conf, conn, counters, account, kind)
    now = quota.database_now(conn)
    plan = current_plan(conn, account.user_id, now)
    used = quota.usage(conn, account.user_id, plan, kind, now)
    if used.exhausted:
        raise _wall(plan, kind, used)
    return Searching(kind, account, plan, plan_access(plan))


def photo_search_allowed(
    request: Request,
    # First: nothing is read or loaded for a visitor without a session.
    account: Searcher,
    conf: Settings,
    conn: Database,
    counters: Counters,
) -> Searching:
    return _may_search("photo", request, conf, conn, counters, account)


def name_search_allowed(
    request: Request,
    account: Searcher,
    conf: Settings,
    conn: Database,
    counters: Counters,
) -> Searching:
    return _may_search("name", request, conf, conn, counters, account)


def _finish_search(
    conn: psycopg.Connection,
    searching: Searching,
    query: str | None,
    category: str | None,
    found: SearchOut,
) -> SearchOut:
    """Count the search if it showed a recent offer, and log it.

    The log serves statistics (zero results, categories). Nothing of a search
    photo is kept.
    """
    account, plan, kind = searching.account, searching.plan, searching.kind
    recent = any(not offer.old for group in found.groups for offer in group.offers)
    with conn.transaction():
        if plan is not None and recent:
            now = quota.database_now(conn)
            if not quota.count(conn, account.user_id, plan, kind, now):
                # Others took the last ones meanwhile: nothing is shown.
                raise _wall(
                    plan, kind, quota.usage(conn, account.user_id, plan, kind, now)
                )
            found.counted = True
        conn.execute(
            "INSERT INTO searches (user_id, device_id, kind, query_text, "
            "category_id, best_tier, results_count, counted) VALUES (%s, %s, %s, "
            "%s, (SELECT id FROM categories WHERE slug = %s), %s, %s, %s)",
            (
                account.user_id if account else None,
                account.device_id if account else None,
                kind,
                query,
                category,
                found.best_tier,
                found.offers_count,
                found.counted,
            ),
        )
    if plan is not None:
        now = quota.database_now(conn)
        found.usage = usage_out(
            quota.usage(conn, account.user_id, plan, kind, now)
        )
    return found


def _search_photo(
    conn: psycopg.Connection,
    engine: PhotoEngine,
    data: bytes,
    crop: tuple[float | None, ...],
    searching: Searching,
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
    access = searching.access
    found = search_out(
        results.photo_results(
            conn, hits, category, similar=access.similar_products
        ),
        access,
    )
    return _finish_search(conn, searching, None, category, found)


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
    # Before the model and the photo: a refused search costs nothing.
    searching: Annotated[Searching, Depends(photo_search_allowed)],
    conn: Database,
    engine: Annotated[PhotoEngine, Depends(photo_engine)],
    # Crop box as fractions (0..1) of the upright photo: all four or none.
    left: float | None = None,
    top: float | None = None,
    width: float | None = None,
    height: float | None = None,
) -> SearchOut:
    data = await _photo_bytes(request)
    return await run_in_threadpool(
        _search_photo, conn, engine, data, (left, top, width, height), searching
    )


@router.get("/search/text")
def search_text(
    searching: Annotated[Searching, Depends(name_search_allowed)],
    conn: Database,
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
        found = search_out(text.text_results(conn, query, filters), searching.access)
    except text.EmptyQuery:
        raise _error(400, "bad_query") from None
    return _finish_search(
        conn, searching, query, category or found.category, found
    )


@router.get("/offers/{offer_id}", dependencies=[Depends(address_limit)])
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


@router.get("/today", dependencies=[Depends(address_limit)])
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
    "/offers/{offer_id}/report",
    status_code=201,
    dependencies=[Depends(_json_only), Depends(report_cap)],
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


# --- Saved offers ---------------------------------------------------------------


class SaveIn(BaseModel):
    offer_id: Annotated[int, Field(gt=0, lt=2**63)]


class SavedIdOut(BaseModel):
    id: int


class SavedOut(BaseModel):
    id: int
    saved_at: datetime
    title: str | None
    post_url: str
    # null: the offer is no longer there. Price and contact are never copied.
    offer: OfferOut | None


class SavedListOut(BaseModel):
    items: list[SavedOut]
    # How many this plan can keep.
    max: int


def _user(account: Account | None) -> Account:
    if account is None:
        raise _error(404, "accounts_off")
    return account


@router.get("/saved")
def saved_offers(account: Searcher, conn: Database) -> SavedListOut:
    user = _user(account)
    kept = saved.listed(conn, user.user_id)
    live = {
        offer.id: offer
        for offer in results.fetch_offers(
            conn, offers=[s.offer_id for s in kept if s.offer_id is not None]
        )
    }
    return SavedListOut(
        items=[
            SavedOut(
                id=s.id,
                saved_at=s.saved_at,
                title=s.title,
                post_url=s.post_url,
                offer=offer_out(live[s.offer_id]) if s.offer_id in live else None,
            )
            for s in kept
        ],
        max=current_plan(conn, user.user_id).limits.saved_max,
    )


@router.post("/saved", status_code=201)
def save_offer(body: SaveIn, account: Searcher, conn: Database) -> SavedIdOut:
    user = _user(account)
    found = results.fetch_offers(conn, offers=[body.offer_id])
    if not found:
        raise _error(404, "offer_not_found")
    offer = found[0]
    try:
        number = saved.save(
            conn,
            user.user_id,
            offer_id=offer.id,
            channel_id=offer.channel_id,
            title=offer.title,
            post_url=offer.post_url,
            most=current_plan(conn, user.user_id).limits.saved_max,
        )
    except saved.SavedLimit as limit:
        raise _error(403, "saved_limit", max=limit.most) from None
    return SavedIdOut(id=number)


@router.delete("/saved/{saved_id}", status_code=204)
def forget_offer(saved_id: int, account: Searcher, conn: Database) -> None:
    user = _user(account)
    if not (0 < saved_id < 2**63 and saved.remove(conn, user.user_id, saved_id)):
        raise _error(404, "saved_not_found")


@router.get(
    "/images/{key:path}", response_class=Response, dependencies=[Depends(image_cap)]
)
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


# --- Arrival alerts (task 22) ---------------------------------------------------

# Version of the consent text shown before the Telegram link. Change it with the text.
ALERT_CONSENT_VERSION = "v1"


class AlertIn(BaseModel):
    query: Annotated[str, Field(min_length=2, max_length=80)]


class AlertOut(BaseModel):
    id: int
    query: str
    created_at: datetime


class AlertListOut(BaseModel):
    items: list[AlertOut]
    max: int
    # none | pending | active
    telegram: str


class TelegramLinkIn(BaseModel):
    # The checkbox. False is refused: no chat_id is kept without it.
    consent: bool


class TelegramLinkOut(BaseModel):
    url: str


@router.get("/alerts")
def alert_list(account: Searcher, conn: Database) -> AlertListOut:
    user = _user(account)
    return AlertListOut(
        items=[
            AlertOut(id=a.id, query=a.query, created_at=a.created_at)
            for a in alerts.listed(conn, user.user_id)
        ],
        max=current_plan(conn, user.user_id).limits.alerts_max,
        telegram=alerts.link_state(conn, user.user_id),
    )


@router.post("/alerts", status_code=201)
def alert_create(body: AlertIn, account: Searcher, conn: Database) -> SavedIdOut:
    user = _user(account)
    try:
        number = alerts.create(
            conn,
            user.user_id,
            body.query,
            most=current_plan(conn, user.user_id).limits.alerts_max,
        )
    except alerts.AlertLimit as limit:
        raise _error(403, "alert_limit", max=limit.most) from None
    except text.EmptyQuery:
        raise _error(422, "empty_query") from None
    return SavedIdOut(id=number)


@router.delete("/alerts/{alert_id}", status_code=204)
def alert_delete(alert_id: int, account: Searcher, conn: Database) -> None:
    user = _user(account)
    if not (0 < alert_id < 2**63 and alerts.remove(conn, user.user_id, alert_id)):
        raise _error(404, "alert_not_found")


@router.post("/telegram/link")
def telegram_link(
    body: TelegramLinkIn, account: Searcher, conn: Database
) -> TelegramLinkOut:
    user = _user(account)
    bot = os.environ.get("TELEGRAM_BOT_USERNAME", "").strip().lstrip("@")
    if not bot:
        raise _error(503, "bot_not_set")
    try:
        token = alerts.start_link(
            conn, user.user_id, consent=body.consent, version=ALERT_CONSENT_VERSION
        )
    except alerts.ConsentMissing:
        raise _error(422, "consent_required") from None
    return TelegramLinkOut(url=f"https://t.me/{bot}?start={token}")


@router.delete("/telegram/link", status_code=204)
def telegram_unlink(account: Searcher, conn: Database) -> None:
    alerts.unlink(conn, user_id=_user(account).user_id)
