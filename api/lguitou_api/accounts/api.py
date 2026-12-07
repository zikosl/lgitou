"""Login, logout and account deletion (docs/decisions/0009, P1).

With ACCOUNTS=off (this machine only) nobody logs in: these endpoints say so and
the search asks for nothing.
"""

import ipaddress
import secrets
import sys
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from lguitou_api import limits
from lguitou_api.accounts import (
    billing,
    burst,
    devices,
    events,
    mail,
    otp,
    plans,
    quota,
    sessions,
    settings,
)
from lguitou_api.http import Database, error

router = APIRouter(prefix="/auth")

COOKIE = "lg_session"
# Says which phone or browser this is. Kept after logout.
DEVICE_COOKIE = "lg_device"
# The longest that browsers keep a cookie.
DEVICE_LIFETIME = timedelta(days=400)
# Methods that change nothing.
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

Sender = Callable[[str, str], None]


# --- Dependencies (some replaced in tests) --------------------------------------


def auth_settings() -> settings.Settings:
    return settings.load()


Settings = Annotated[settings.Settings, Depends(auth_settings)]


def check_request(request: Request, response: Response, conf: Settings) -> None:
    """Applied to every endpoint.

    Answers depend on who asks: nothing keeps them. A request that changes
    something must come from our own pages, which browsers state in Origin.
    """
    response.headers["Cache-Control"] = "no-store"
    if conf.accounts and request.method not in SAFE_METHODS:
        if request.headers.get("origin") not in conf.origins:
            raise error(403, "bad_origin")


def limiter() -> limits.RedisLimiter:
    return limits.default_limiter()


def _print_code(email: str, code: str) -> None:
    print(f"OTP (dev) {email}: {code}", file=sys.stderr, flush=True)


def code_sender(conf: Settings) -> Sender | None:
    """How a code reaches its owner: the local terminal, else the mail server."""
    return _print_code if conf.otp_dev_print else mail.sender()


def current_account(request: Request, conn: Database) -> sessions.Account | None:
    token = request.cookies.get(COOKIE)
    return sessions.find(conn, token) if token else None


MaybeAccount = Annotated[sessions.Account | None, Depends(current_account)]


def require_account(conf: Settings, account: MaybeAccount) -> sessions.Account | None:
    """The logged-in user. None only when accounts are off."""
    if not conf.accounts:
        return None
    if account is None:
        raise error(401, "auth_required")
    return account


def viewer_access(
    conf: Settings, conn: Database, account: MaybeAccount
) -> plans.Access:
    """What the answers to this visitor may show."""
    if not conf.accounts:
        return plans.EVERYTHING
    if account is None:
        return plans.visitor_access(conn)
    return plans.access(plans.current_plan(conn, account.user_id))


Counters = Annotated[limits.RedisLimiter, Depends(limiter)]


def address(request: Request) -> str:
    """The network address that limits count. In production uvicorn takes it from
    the header our own proxy sets (infra/deploy); the code never reads a header.
    One IPv6 line holds a whole /64: its addresses count as one.
    """
    host = request.client.host if request.client else "unknown"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return host
    if ip.version == 4:
        return str(ip)
    if ip.ipv4_mapped is not None:
        return str(ip.ipv4_mapped)
    return str(ipaddress.ip_network((ip, 64), strict=False))


def check_burst(
    request: Request,
    conf: settings.Settings,
    conn,
    counters: limits.RedisLimiter,
    account: sessions.Account | None = None,
    kind: str = "any",
) -> None:
    """The hidden limits of this request. Nothing without accounts."""
    if not conf.accounts:
        return
    try:
        burst.check(
            conn,
            counters,
            ip=address(request),
            user_id=account.user_id if account else None,
            device_id=account.device_id if account else None,
            kind=kind,
        )
    except burst.TooFast as refused:
        raise error(429, "too_fast", retry_after=refused.retry_after) from None


def address_limit(
    request: Request, conf: Settings, conn: Database, counters: Counters
) -> None:
    """For endpoints open to visitors: the limit of the network address."""
    check_burst(request, conf, conn, counters)


def address_cap(name: str, most: int, window_seconds: int):
    """A limit per address with its own counter, so that it never eats the search
    budget of the phones behind one mobile address. Open when Redis is down.
    """

    def check(request: Request, conf: Settings, counters: Counters) -> None:
        if not conf.accounts:
            return
        try:
            hits = counters.hit(f"cap:{name}:{address(request)}", window_seconds)
        except limits.LimiterUnavailable:
            return
        if hits > most:
            raise error(429, "too_fast", retry_after=window_seconds)

    return check


# Hidden anti-abuse caps (estimates, to review with real traffic). High enough for
# many sellers behind one carrier address.
price_cap = address_cap("prices", 120, 60)
image_cap = address_cap("images", 900, 60)
report_cap = address_cap("report", 30, 3600)


def _accounts_on(conf: Settings) -> None:
    if not conf.accounts:
        raise error(404, "accounts_off")


# --- Endpoints ------------------------------------------------------------------


class CodeRequest(BaseModel):
    email: Annotated[str, Field(max_length=300)]


class CodeSent(BaseModel):
    sent: bool


class CodeCheck(BaseModel):
    email: Annotated[str, Field(max_length=300)]
    code: Annotated[str, Field(max_length=20)]


class UserOut(BaseModel):
    email: str | None
    created_at: datetime


class LoginOut(BaseModel):
    user: UserOut
    # The account was made by this login.
    new_account: bool


class UsageOut(BaseModel):
    week_left: int
    week_limit: int
    month_left: int
    month_limit: int
    week_resets_at: datetime
    month_resets_at: datetime


class PlanOut(BaseModel):
    code: str
    # The end of a paid plan.
    ends_at: datetime | None
    # Set during the trial week.
    trial_until: datetime | None
    photo: UsageOut
    name: UsageOut


class MeOut(BaseModel):
    # False: no login, no limit (this machine only).
    accounts: bool
    user: UserOut | None
    plan: PlanOut | None = None


def usage_out(found: quota.Usage) -> UsageOut:
    return UsageOut(
        week_left=found.week_left,
        week_limit=found.week_limit,
        month_left=found.month_left,
        month_limit=found.month_limit,
        week_resets_at=found.week_resets_at,
        month_resets_at=found.month_resets_at,
    )


class DeleteRequest(BaseModel):
    confirm: Literal["delete"]


def _email(raw: str) -> str:
    email = otp.normalize_email(raw)
    if email is None:
        raise error(400, "bad_email")
    return email


@router.post(
    "/otp/request",
    status_code=202,
    dependencies=[Depends(_accounts_on), Depends(address_limit)],
)
def request_code(
    body: CodeRequest,
    request: Request,
    conn: Database,
    conf: Settings,
    send: Annotated[Sender | None, Depends(code_sender)],
    counters: Annotated[limits.RedisLimiter, Depends(limiter)],
) -> CodeSent:
    """The same answer whether the address has an account or not."""
    email = _email(body.email)
    if send is None:
        raise error(503, "email_unavailable")
    # The peer of the connection. A header sent by the client proves nothing.
    peer = request.client.host if request.client else "unknown"
    try:
        asked = counters.hit(f"otp:ip:{peer}", 3600)
    except limits.LimiterUnavailable:
        # Closed: without the counter, codes could be asked for without end.
        raise error(503, "service_unavailable") from None
    if asked > otp.PER_IP_HOUR:
        raise error(429, "too_many_codes")
    try:
        code = otp.create_code(conn, conf.key, email)
    except otp.TooManyCodes:
        raise error(429, "too_many_codes") from None
    try:
        send(email, code)
    except mail.MailError as problem:
        print(f"OTP mail failed: {problem}", file=sys.stderr, flush=True)
        raise error(503, "email_unavailable") from None
    return CodeSent(sent=True)


@router.post(
    "/otp/verify", dependencies=[Depends(_accounts_on), Depends(address_limit)]
)
def verify_code(
    body: CodeCheck,
    request: Request,
    response: Response,
    conn: Database,
    conf: Settings,
) -> LoginOut:
    email = _email(body.email)
    code = body.code.strip()
    well_formed = len(code) == otp.DIGITS and code.isascii() and code.isdigit()
    if not well_formed or not otp.verify_code(conn, conf.key, email, code):
        raise error(400, "bad_code")
    device = request.cookies.get(DEVICE_COOKIE)
    if not device or len(device) > 100:
        device = secrets.token_urlsafe(sessions.TOKEN_BYTES)
    device_hash = devices.keyed(conf.key, "device", device)
    try:
        # A refused device leaves nothing behind, not even a new account.
        with conn.transaction():
            devices.lock_device(conn, device_hash)
            user_id, created = sessions.user_for_email(conn, email)
            if created:
                devices.claim_trial(conn, conf.key, user_id, email, device_hash)
            limits = plans.current_plan(conn, user_id).limits
            device_id = devices.register(conn, user_id, device_hash, limits)
            previous = request.cookies.get(COOKIE)
            if previous:
                sessions.end(conn, previous)
            token = sessions.start(conn, user_id, device_id)
            sessions.keep_newest(conn, user_id, limits.active_sessions_max)
    except devices.DeviceRefused as refused:
        until = refused.available_at
        raise error(
            403, refused.code,
            **({"available_at": until.isoformat()} if until else {}),
        ) from None

    def keep(name: str, value: str, lifetime: timedelta) -> None:
        response.set_cookie(
            name,
            value,
            max_age=int(lifetime.total_seconds()),
            path="/",
            httponly=True,
            samesite="lax",
            secure=not conf.local,
        )

    keep(COOKIE, token, sessions.LIFETIME)
    keep(DEVICE_COOKIE, device, DEVICE_LIFETIME)
    account = sessions.find(conn, token)
    return LoginOut(
        user=UserOut(email=account.email, created_at=account.created_at),
        new_account=created,
    )


def _forget_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE, path="/")


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, conn: Database) -> None:
    token = request.cookies.get(COOKIE)
    if token:
        sessions.end(conn, token)
    _forget_cookie(response)


@router.get("/me")
def me(conf: Settings, conn: Database, account: MaybeAccount) -> MeOut:
    """Who is signed in, with the plan and what is left of its limits."""
    if not conf.accounts or account is None:
        return MeOut(accounts=conf.accounts, user=None)
    now = quota.database_now(conn)
    plan = plans.current_plan(conn, account.user_id, now)
    used = {
        kind: usage_out(quota.usage(conn, account.user_id, plan, kind, now))
        for kind in quota.KINDS
    }
    return MeOut(
        accounts=True,
        user=UserOut(email=account.email, created_at=account.created_at),
        plan=PlanOut(
            code=plan.code,
            ends_at=plan.ends_at,
            trial_until=plan.trial_until,
            **used,
        ),
    )


class NextPlanOut(BaseModel):
    code: str
    photo_week: int
    photo_month: int
    name_week: int
    name_month: int
    # {"30": 990, "90": 2590}
    prices: dict[int, int]


class UpgradeOut(BaseModel):
    current: str
    # null at the biggest plan.
    next: NextPlanOut | None
    # Days chosen before the seller touches anything.
    preselected: int
    # null: payment is not open, no button is shown.
    whatsapp: str | None


@router.get("/upgrade", dependencies=[Depends(_accounts_on)])
def upgrade(
    conn: Database,
    account: Annotated[sessions.Account | None, Depends(require_account)],
) -> UpgradeOut:
    plan, found, days = billing.upgrade(conn, account.user_id)
    return UpgradeOut(
        current=plan.code,
        next=None if found is None else NextPlanOut(**asdict(found)),
        preselected=days,
        whatsapp=billing.whatsapp_number(),
    )


class FoundingOut(BaseModel):
    open: bool
    taken: int
    limit: int
    until: str


@router.get("/founding", dependencies=[Depends(_accounts_on), Depends(price_cap)])
def founding(conn: Database) -> FoundingOut:
    """Public: how many founding places are really taken."""
    return FoundingOut(**asdict(billing.founding_status(conn)))


class ListedPlanOut(BaseModel):
    code: str
    accounts: int
    photo_week: int
    photo_month: int
    name_week: int
    name_month: int
    # null: no limit.
    offers_per_search: int | None
    comparison: bool
    similar_products: bool
    price_history_days: int | None
    arrived_today_feed: str
    arrived_today_limit: int | None
    arrived_today_filters: bool
    alerts_max: int
    saved_max: int
    devices_max: int
    trial_days: int
    prices: dict[int, int]
    locked: bool


class PlansOut(BaseModel):
    plans: list[ListedPlanOut]
    founding: FoundingOut
    # null: nobody is signed in.
    current: str | None
    preselected: int
    # null: payment is not open, no button is shown.
    whatsapp: str | None


@router.get("/plans", dependencies=[Depends(_accounts_on), Depends(price_cap)])
def price_list(conn: Database, account: MaybeAccount) -> PlansOut:
    """Public. A signed-in founder sees the price kept for them."""
    user_id = account.user_id if account else None
    return PlansOut(
        plans=[ListedPlanOut(**asdict(p)) for p in billing.catalogue(conn, user_id)],
        founding=FoundingOut(**asdict(billing.founding_status(conn))),
        current=plans.current_plan(conn, user_id).code if account else None,
        preselected=billing.preselected_days(conn, user_id) if account else 30,
        whatsapp=billing.whatsapp_number(),
    )


events_router = APIRouter()


class EventIn(BaseModel):
    # A name outside the list is a 422.
    name: Literal[
        "quota_wall_seen",
        "upgrade_whatsapp_click",
        "upgrade_panel_open",
        "save_offer",
        "search_zero_result_seen",
        "plan_view",
    ]
    props: dict[str, str | int | bool] = Field(default_factory=dict, max_length=8)


def _event_subject(
    request: Request, conf: settings.Settings, conn, account: sessions.Account | None
) -> tuple[int, int | None]:
    """(user, device) of a session, else of a known device. Else 401."""
    if account is not None:
        return account.user_id, account.device_id
    cookie = request.cookies.get(DEVICE_COOKIE)
    if cookie and len(cookie) <= 100:
        row = conn.execute(
            "SELECT user_id, id FROM devices WHERE device_hash = %s "
            "AND revoked_at IS NULL ORDER BY last_seen_at DESC LIMIT 1",
            (devices.keyed(conf.key, "device", cookie),),
        ).fetchone()
        if row:
            return row[0], row[1]
    raise error(401, "auth_required")


@events_router.post("/events", status_code=204)
def add_event(
    body: EventIn,
    request: Request,
    conf: Settings,
    conn: Database,
    counters: Counters,
    account: MaybeAccount,
) -> None:
    """Fire and forget. Nothing is written with accounts off."""
    if not conf.accounts:
        return
    user_id, device_id = _event_subject(request, conf, conn, account)
    # No limit per network address: shared by many phones, and it would eat the
    # search budget. Events need a session or a known device anyway.
    try:
        # Open when Redis is down: a lost or extra event costs little.
        sent = counters.hit(f"events:user:{user_id}", 60)
    except limits.LimiterUnavailable:
        sent = 0
    if sent > events.PER_MINUTE:
        raise error(429, "too_fast", retry_after=60)
    try:
        events.record(
            conn, body.name, body.props, user_id=user_id, device_id=device_id
        )
    except events.BadProps:
        raise error(422, "bad_props") from None


@router.post("/account/delete", status_code=204, dependencies=[Depends(_accounts_on)])
def delete_account(
    body: DeleteRequest,
    response: Response,
    conn: Database,
    account: Annotated[sessions.Account | None, Depends(require_account)],
) -> None:
    sessions.delete_account(conn, account.user_id)
    _forget_cookie(response)
