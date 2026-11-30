"""One process holds the model; the API workers and the jobs ask it.

    python -m lguitou_api.search.embed_server          (127.0.0.1:8001)

Then set EMBED_URL=http://127.0.0.1:8001 for the API workers, the indexer and
the evaluation: none of them loads the model (about 600 MB of weights each).
Without EMBED_URL every process loads its own, as before.

It listens on this machine only, and there is no option to change that: there is
no authentication. Pictures are received as raw pixels, used and forgotten.
"""

import argparse
import sys
import threading

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from lguitou_api.search.embed import (
    BATCH_SIZE,
    DEFAULT_PORT,
    MAX_REMOTE_SIDE,
    EmbedderUnavailable,
    load_clip,
)
from lguitou_api.search.vectors import EMBEDDING_DIM

HOST = "127.0.0.1"
MAX_TEXTS = 64
MAX_TEXT_LENGTH = 300


class Texts(BaseModel):
    texts: list[str]


def _sizes(header: str) -> list[tuple[int, int]]:
    """"640x480,32x32": width and height of each picture of the body."""
    try:
        sizes = [
            (int(width), int(height))
            for width, height in (part.split("x") for part in header.split(","))
        ]
    except ValueError:
        raise HTTPException(400, "bad X-Sizes") from None
    if not 0 < len(sizes) <= BATCH_SIZE or not all(
        0 < side <= MAX_REMOTE_SIDE for size in sizes for side in size
    ):
        raise HTTPException(400, "bad X-Sizes")
    return sizes


def create_app(embedder) -> FastAPI:
    """``embedder`` has ``embed``, ``embed_texts`` and ``name``."""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    # One inference at a time: the model already uses every core.
    lock = threading.Lock()

    def locked(function, values):
        with lock:
            return function(values)

    @app.get("/info")
    def info() -> dict:
        return {"name": getattr(embedder, "name", "unknown"), "dim": EMBEDDING_DIM}

    @app.post("/images")
    async def images(request: Request) -> dict:
        from PIL import Image

        sizes = _sizes(request.headers.get("x-sizes", ""))
        expected = sum(width * height * 3 for width, height in sizes)
        data = bytearray()
        async for chunk in request.stream():
            data += chunk
            if len(data) > expected:
                break
        if len(data) != expected:
            raise HTTPException(400, "body does not match X-Sizes")
        pictures, start = [], 0
        for width, height in sizes:
            end = start + width * height * 3
            pictures.append(Image.frombytes("RGB", (width, height), bytes(data[start:end])))
            start = end
        return {"vectors": await run_in_threadpool(locked, embedder.embed, pictures)}

    @app.post("/texts")
    def texts(body: Texts) -> dict:
        if not 0 < len(body.texts) <= MAX_TEXTS or any(
            len(text) > MAX_TEXT_LENGTH for text in body.texts
        ):
            raise HTTPException(400, "too many or too long texts")
        return {"vectors": locked(embedder.embed_texts, body.texts)}

    return app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m lguitou_api.search.embed_server")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args(argv)
    try:
        # Loads .env first.
        from lguitou_api import config  # noqa: F401

        embedder = load_clip()
    except (EmbedderUnavailable, ImportError) as error:
        print(f"embed_server: {error}", file=sys.stderr)
        return 1
    import uvicorn

    uvicorn.run(create_app(embedder), host=HOST, port=args.port, access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
