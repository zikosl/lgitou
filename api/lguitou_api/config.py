"""Settings read from the environment, with the repository .env as a local fallback."""

import os
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv

# api/lguitou_api/config.py -> repository root (editable install).
REPO_ROOT = Path(__file__).resolve().parents[2]

# Variables already present in the environment win over the file.
load_dotenv(REPO_ROOT / ".env")


def legal_gate() -> bool:
    """Whether AI steps need the channel owner's written agreement.

    LEGAL_GATE is off by default (docs/decisions/0007): every collected post of a
    shown channel is read and searchable. "on" restores the rule of decision
    0005. Any other word is refused rather than guessed.
    """
    value = os.environ.get("LEGAL_GATE", "").strip().lower()
    if value in ("", "off"):
        return False
    if value == "on":
        return True
    raise ValueError(f"LEGAL_GATE must be on or off, not {value!r}")


def database_url() -> str:
    """Return the PostgreSQL connection URL.

    DATABASE_URL is used as is when set. Otherwise the URL is built from the
    POSTGRES_* variables that docker-compose reads, so the password lives in
    one place.
    """
    explicit = os.environ.get("DATABASE_URL")
    if explicit:
        return explicit

    password = os.environ.get("POSTGRES_PASSWORD")
    if not password:
        raise RuntimeError(
            "POSTGRES_PASSWORD is not set. Copy .env.example to .env and fill it in."
        )

    user = os.environ.get("POSTGRES_USER") or "lguitou"
    host = os.environ.get("POSTGRES_HOST") or "127.0.0.1"
    port = os.environ.get("POSTGRES_PORT") or "5432"
    name = os.environ.get("POSTGRES_DB") or "lguitou"
    return (
        f"postgresql://{quote(user, safe='')}:{quote(password, safe='')}"
        f"@{host}:{port}/{quote(name, safe='')}"
    )
