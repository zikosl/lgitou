"""Login, logout and account deletion (docs/decisions/0009, P1).

With ACCOUNTS=off (this machine only) nobody logs in: these endpoints say so and
the search asks for nothing.
"""

import sys
from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from lguitou_api import limits
from lguitou_api.accounts import otp, sessions, settings
from lguitou_api.http import Database, error

router = APIRouter(prefix="/auth")

COOKIE = "lg_session"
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
    """How a code reaches its owner. No mail server yet: the local terminal only."""
    return _print_code if conf.otp_dev_print else None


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


class MeOut(BaseModel):
    # False: no login, no limit (this machine only).
    accounts: bool
    user: UserOut | None


class DeleteRequest(BaseModel):
    confirm: Literal["delete"]


def _email(raw: str) -> str:
    email = otp.normalize_email(raw)
    if email is None:
        raise error(400, "bad_email")
    return email


@router.post("/otp/request", status_code=202, dependencies=[Depends(_accounts_on)])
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
    send(email, code)
    return CodeSent(sent=True)


@router.post("/otp/verify", dependencies=[Depends(_accounts_on)])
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
    user_id, created = sessions.user_for_email(conn, email)
    previous = request.cookies.get(COOKIE)
    if previous:
        sessions.end(conn, previous)
    token = sessions.start(conn, user_id)
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(sessions.LIFETIME.total_seconds()),
        path="/",
        httponly=True,
        samesite="lax",
        secure=not conf.local,
    )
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
def me(conf: Settings, account: MaybeAccount) -> MeOut:
    if not conf.accounts or account is None:
        return MeOut(accounts=conf.accounts, user=None)
    return MeOut(
        accounts=True,
        user=UserOut(email=account.email, created_at=account.created_at),
    )


@router.post("/account/delete", status_code=204, dependencies=[Depends(_accounts_on)])
def delete_account(
    body: DeleteRequest,
    response: Response,
    conn: Database,
    account: Annotated[sessions.Account | None, Depends(require_account)],
) -> None:
    sessions.delete_account(conn, account.user_id)
    _forget_cookie(response)
