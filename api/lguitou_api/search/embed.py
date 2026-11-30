"""Photo embeddings with OpenCLIP on CPU.

The weights are read from a local file whose SHA-256 is pinned. Nothing is ever
downloaded here: fetching the weights is a manual step (README.md).
"""

import hashlib
import os
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from lguitou_api.search.vectors import EMBEDDING_DIM, normalize_l2

if TYPE_CHECKING:
    from PIL import Image

DEFAULT_MODEL = "ViT-B-32"
BATCH_SIZE = 16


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
