"""Photo embeddings with OpenCLIP on CPU.

The weights are read from a local file whose SHA-256 is pinned. Nothing is ever
downloaded here: fetching the weights is a manual step (README.md).

With EMBED_URL set, the model is not loaded here: one local process holds it
(lguitou_api.search.embed_server) and answers over HTTP.
"""

import hashlib
import json
import math
import os
import urllib.request
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol
from urllib.parse import urlsplit

from lguitou_api.search.vectors import EMBEDDING_DIM, normalize_l2

if TYPE_CHECKING:
    from PIL import Image

DEFAULT_MODEL = "ViT-B-32"
BATCH_SIZE = 16
# The embedding process.
DEFAULT_PORT = 8001
MAX_REMOTE_SIDE = 2048
REMOTE_TIMEOUT = 120.0
_LOOPBACK = ("127.0.0.1", "localhost", "::1")


class EmbedderUnavailable(RuntimeError):
    """No usable weights file. Photo search cannot run."""


class Embedder(Protocol):
    def embed(self, images: "Sequence[Image.Image]") -> list[list[float]]:
        """One unit vector of 512 values per RGB picture, in the same order."""


class ClipEmbedder:
    """An OpenCLIP model that is already loaded."""

    def __init__(self, model, preprocess: Callable, tokenize: Callable | None = None):
        self._model = model.eval()
        self._preprocess = preprocess
        self._tokenize = tokenize

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Unit vectors of short English sentences (categories)."""
        import torch

        if self._tokenize is None:
            raise EmbedderUnavailable("this embedder was loaded without a tokenizer")
        with torch.inference_mode():
            output = self._model.encode_text(self._tokenize(list(texts)))
        return [normalize_l2(row) for row in output.tolist()]

    def embed(self, images: "Sequence[Image.Image]") -> list[list[float]]:
        import torch

        vectors: list[list[float]] = []
        for start in range(0, len(images), BATCH_SIZE):
            batch = torch.stack(
                [self._preprocess(image) for image in images[start : start + BATCH_SIZE]]
            )
            with torch.inference_mode():
                output = self._model.encode_image(batch)
            if output.shape[1] != EMBEDDING_DIM:
                raise EmbedderUnavailable(
                    f"the model gives {output.shape[1]} values, "
                    f"the database holds {EMBEDDING_DIM}"
                )
            vectors.extend(normalize_l2(row) for row in output.tolist())
        return vectors


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while chunk := file.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def checked_weights(environ=os.environ) -> tuple[Path, str]:
    """The weights file and model name from the environment, hash verified."""
    path = environ.get("CLIP_WEIGHTS", "").strip()
    expected = environ.get("CLIP_WEIGHTS_SHA256", "").strip().lower()
    if not path or not expected:
        raise EmbedderUnavailable("set CLIP_WEIGHTS and CLIP_WEIGHTS_SHA256 in .env")
    weights = Path(path)
    if not weights.is_file():
        raise EmbedderUnavailable(f"weights file not found: {weights}")
    if file_sha256(weights) != expected:
        raise EmbedderUnavailable(f"SHA-256 mismatch for {weights}: file not loaded")
    return weights, environ.get("CLIP_MODEL", "").strip() or DEFAULT_MODEL


def _http(base: str) -> Callable[[str, bytes | None, dict], bytes]:
    # No proxy of the machine: the pictures never leave it.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def send(path: str, body: bytes | None, headers: dict) -> bytes:
        request = urllib.request.Request(base + path, data=body, headers=headers)
        with opener.open(request, timeout=REMOTE_TIMEOUT) as response:
            return response.read()

    return send


class RemoteEmbedder:
    """The model of the embedding process on this machine."""

    def __init__(self, url: str, send: Callable | None = None):
        parts = urlsplit(url)
        if parts.scheme != "http" or parts.hostname not in _LOOPBACK:
            raise EmbedderUnavailable("EMBED_URL must be http://127.0.0.1:<port>")
        self._send = send or _http(url.rstrip("/"))
        info = self._ask("/info")
        if info.get("dim") != EMBEDDING_DIM:
            raise EmbedderUnavailable("the embedding process holds another model size")
        self.name = str(info.get("name"))

    def _ask(self, path: str, body: bytes | None = None, headers=None) -> dict:
        try:
            answer = json.loads(self._send(path, body, headers or {}))
        except (OSError, ValueError) as error:
            raise EmbedderUnavailable(
                f"embedding process: {type(error).__name__}"
            ) from error
        if not isinstance(answer, dict):
            raise EmbedderUnavailable("embedding process: unexpected answer")
        return answer

    def _vectors(self, answer: dict, count: int) -> list[list[float]]:
        vectors = answer.get("vectors")
        if (
            not isinstance(vectors, list)
            or len(vectors) != count
            or not all(
                isinstance(v, list)
                and len(v) == EMBEDDING_DIM
                and all(isinstance(x, (int, float)) and math.isfinite(x) for x in v)
                for v in vectors
            )
        ):
            raise EmbedderUnavailable("embedding process: unexpected vectors")
        return vectors

    def embed(self, images: "Sequence[Image.Image]") -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(images), BATCH_SIZE):
            batch = images[start : start + BATCH_SIZE]
            # Raw pixels: the same picture as in this process, nothing re-encoded.
            body = b"".join(image.convert("RGB").tobytes() for image in batch)
            headers = {
                "Content-Type": "application/octet-stream",
                "X-Sizes": ",".join(f"{i.width}x{i.height}" for i in batch),
            }
            vectors += self._vectors(self._ask("/images", body, headers), len(batch))
        return vectors

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        body = json.dumps({"texts": list(texts)}).encode()
        answer = self._ask("/texts", body, {"Content-Type": "application/json"})
        return self._vectors(answer, len(texts))


def load_embedder(environ=os.environ):
    """The embedding process when EMBED_URL is set, else the model, loaded here."""
    url = environ.get("EMBED_URL", "").strip()
    return RemoteEmbedder(url) if url else load_clip(environ)


def load_clip(environ=os.environ) -> ClipEmbedder:
    weights, model_name = checked_weights(environ)

    import open_clip

    # A path as "pretrained" is read from disk. weights_only refuses pickled code.
    model, _, preprocess = open_clip.create_model_and_transforms(
        model_name, pretrained=str(weights), device="cpu", weights_only=True
    )
    # The tokenizer vocabulary ships with the open_clip package: no download.
    embedder = ClipEmbedder(model, preprocess, open_clip.get_tokenizer(model_name))
    # Written with every evaluation run: which model gave these numbers.
    sha = environ["CLIP_WEIGHTS_SHA256"].strip().lower()
    embedder.name = f"{model_name} sha256:{sha[:12]}"
    return embedder
