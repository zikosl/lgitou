"""Flags of the accounts, read from the environment (docs/decisions/0009).

Anything missing or misspelt falls on the closed side: production, accounts on,
no code printed. Combinations that would open a public server are refused.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass

MIN_KEY_LENGTH = 32

# The web app and the API on this machine. 3100: the web when 3000 is taken.
LOCAL_ORIGINS = frozenset(
    f"http://{host}:{port}"
    for host in ("127.0.0.1", "localhost")
    for port in (3000, 3100, 8000)
)


class SettingsError(RuntimeError):
    """The server must not start with these settings."""


@dataclass(frozen=True)
class Settings:
    # APP_ENV=local: this machine only.
    local: bool
    # ACCOUNTS: login, limits and plans.
    accounts: bool
    # OTP_DEV_PRINT=1: login codes are written in the API terminal.
    otp_dev_print: bool
    # AUTH_HMAC_KEY: keys the stored forms of login codes and trial claims.
    key: bytes
    # Web addresses whose requests that change something are accepted.
    origins: frozenset[str]


def load(environ: Mapping[str, str] | None = None) -> Settings:
    environ = os.environ if environ is None else environ

    def word(name: str) -> str:
        return environ.get(name, "").strip().lower()

    local = word("APP_ENV") == "local"
    accounts = word("ACCOUNTS") != "off"
    printed = word("OTP_DEV_PRINT") == "1"
    key = environ.get("AUTH_HMAC_KEY", "").strip()
    listed = frozenset(
        origin.strip().rstrip("/")
        for origin in environ.get("ALLOWED_ORIGINS", "").split(",")
        if origin.strip()
    )

    if not local and not accounts:
        raise SettingsError("ACCOUNTS=off needs APP_ENV=local (see docs/RUN-LOCAL.md)")
    if not local and printed:
        raise SettingsError("OTP_DEV_PRINT=1 needs APP_ENV=local")
    if accounts and len(key) < MIN_KEY_LENGTH:
        raise SettingsError(
            f"AUTH_HMAC_KEY needs at least {MIN_KEY_LENGTH} characters. On this "
            "machine you may also set APP_ENV=local and ACCOUNTS=off in .env "
            "(see docs/RUN-LOCAL.md)"
        )
    origins = listed or (LOCAL_ORIGINS if local else frozenset())
    if accounts and not origins:
        raise SettingsError("ALLOWED_ORIGINS is needed outside APP_ENV=local")
    return Settings(local, accounts, printed, key.encode(), origins)
