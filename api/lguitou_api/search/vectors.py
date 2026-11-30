"""pgvector values as text, so no extra Python package is needed."""

import math
from collections.abc import Sequence

EMBEDDING_DIM = 512


def to_pgvector(values: Sequence[float]) -> str:
    """The ``[x,y,...]`` form of a 512-dimension embedding."""
    if len(values) != EMBEDDING_DIM:
        raise ValueError(f"expected {EMBEDDING_DIM} values, got {len(values)}")
    if not all(math.isfinite(value) for value in values):
        raise ValueError("embedding contains a value that is not finite")
    return "[" + ",".join(format(float(value), ".8g") for value in values) + "]"


def normalize_l2(values: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in values))
    if norm == 0:
        raise ValueError("cannot normalise a zero vector")
    return [value / norm for value in values]
