"""Which category does a photo belong to? CLIP zero-shot (docs/search.md, tier 4).

The photo vector is compared with the vectors of one short sentence per category.
Not measured yet: the probability threshold is a starting point.
"""

import math
from collections.abc import Mapping, Sequence

from lguitou_api.search import settings

# Softmax temperature of CLIP (its trained logit scale).
LOGIT_SCALE = 100.0
# 'other' takes the photos that fit nowhere. It is never an answer.
NO_CATEGORY = "other"


class CategoryGuesser:
    def __init__(
        self,
        prompt_vectors: Mapping[str, Sequence[float]],
        min_probability: float = settings.CATEGORY_MIN_PROBABILITY,
    ):
        """``prompt_vectors``: category slug -> unit vector of its sentence."""
        if not prompt_vectors:
            raise ValueError("no category to choose from")
        self._vectors = dict(prompt_vectors)
        self._min_probability = min_probability

    @classmethod
    def from_embedder(cls, embedder) -> "CategoryGuesser":
        """``embedder`` has ``embed_texts``, like ClipEmbedder."""
        slugs = list(settings.CATEGORY_PROMPTS)
        vectors = embedder.embed_texts([settings.CATEGORY_PROMPTS[s] for s in slugs])
        return cls(dict(zip(slugs, vectors, strict=True)))

    def guess(self, image_vector: Sequence[float]) -> str | None:
        logits = {
            slug: LOGIT_SCALE * sum(a * b for a, b in zip(image_vector, vector, strict=True))
            for slug, vector in self._vectors.items()
        }
        top = max(logits.values())
        weights = {slug: math.exp(value - top) for slug, value in logits.items()}
        best = max(weights, key=weights.get)
        if best == NO_CATEGORY:
            return None
        if weights[best] / sum(weights.values()) < self._min_probability:
            return None
        return best
