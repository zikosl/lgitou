"""FastAPI application. Product endpoints are added by later tasks."""

from fastapi import FastAPI

from lguitou_api import __version__
from lguitou_api.search.api import router as search_router

app = FastAPI(title="Lguitou API", version=__version__)
app.include_router(search_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check. It does not touch the database or Redis."""
    return {"status": "ok"}
