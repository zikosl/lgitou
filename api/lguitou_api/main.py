"""FastAPI application. Product endpoints are added by later tasks."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from lguitou_api import __version__
from lguitou_api.accounts import settings
from lguitou_api.accounts.api import check_request
from lguitou_api.accounts.api import events_router
from lguitou_api.accounts.api import router as accounts_router
from lguitou_api.search.api import router as search_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Refuses to start rather than serve with unsafe or unusable settings.
    settings.load()
    yield


app = FastAPI(
    title="Lguitou API",
    version=__version__,
    lifespan=lifespan,
    dependencies=[Depends(check_request)],
)
app.include_router(accounts_router)
app.include_router(events_router)
app.include_router(search_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check. It does not touch the database or Redis."""
    return {"status": "ok"}
