"""What every endpoint shares: a database connection and the shape of errors."""

from collections.abc import Iterator
from typing import Annotated

import psycopg
from fastapi import Depends, HTTPException

from lguitou_api.config import database_url


def error(status: int, code: str, **details) -> HTTPException:
    """The client translates ``code``; no internal message leaves the server."""
    return HTTPException(status, detail={"code": code, **details})


def connection() -> Iterator[psycopg.Connection]:
    try:
        conn = psycopg.connect(database_url(), autocommit=True, connect_timeout=5)
    except (psycopg.OperationalError, RuntimeError):
        raise error(503, "database_unavailable") from None
    with conn:
        yield conn


Database = Annotated[psycopg.Connection, Depends(connection)]
