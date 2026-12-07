"""Every tunable number of the search, in one place.

All of them are STARTING POINTS taken from docs/search.md and
docs/review/package-final.md. None is calibrated: no labelled evaluation set
exists yet. Change one only with before/after numbers on the evaluation set.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Thresholds:
    """Image similarity (cosine, 0..1) and clustering. Starting points, uncalibrated."""

    # pHash Hamming distance (64 bits) up to which two photos show the same product.
    phash_max_distance: int = 4
    # Result tiers of a photo search.
    same_product: float = 0.90  # tier 1
    very_close: float = 0.80  # tier 2
    similar: float = 0.70  # tier 3
    # Clustering: an offer joins the nearest product centroid from this similarity.
    cluster_join: float = 0.92


@dataclass(frozen=True)
class TextTuning:
    """Text search engines. Starting points, tuned on synthetic data only."""

    rrf_k: int = 60
    # pg_trgm word similarity from which a row is a candidate (docs/search.md).
    trigram_candidate: float = 0.3
    # Word similarity from which a misspelled word counts as matched (tier 2),
    # when the typed word is unknown to the synonyms table...
    fuzzy_unknown_word: float = 0.6
    # ... and when it is a known word, so most likely spelled as intended.
    fuzzy_known_word: float = 0.75
    # Shorter words are never matched by similarity: too many collisions.
    fuzzy_min_length: int = 4
    # Shorter phonetic keys never match on their own ("sk" is sac, souk, ...).
    phonetic_min_length: int = 3
    # Multiplicative RRF boosts.
    boost_fresh: float = 0.10  # posted less than fresh_boost_days ago
    boost_has_price: float = 0.05
    boost_verified: float = 0.05
    fresh_boost_days: int = 7
    # Rows kept per engine query.
    candidates_per_query: int = 300
    max_concepts: int = 8


# Offer age, package-final section 4.4 (R2-04), counted from the last
# (re)publication (offers.posted_at). Up to FRESH_DAYS: shown normally. Up to
# MAX_AGE_DAYS: shown only when a search finds nothing newer, flagged old.
# Beyond: never shown.
FRESH_DAYS = 30
MAX_AGE_DAYS = 60

# Values of the "posted in the last N days" filter.
AGE_FILTERS = (7, 30)

# In a product group, a newer publication of a channel replaces the older ones of
# the same channel, so an outdated price is never listed as the cheapest.
LATEST_PUBLICATION_PER_CHANNEL = True

# Channels whose offers can be shown. 'removed' and 'pending' never are.
VISIBLE_CHANNEL_STATUSES = ("active", "paused")

# Images returned by the vector search before grouping (docs/search.md: CLIP top-50).
PHOTO_TOP_IMAGES = 50
PHOTO_PHASH_MATCHES = 200
MAX_GROUPS = 20
# A query is stored in searches.query_text, limited to 200 characters.
MAX_QUERY_LENGTH = 200

# pgvector 0.8 HNSW settings for filtered queries.
HNSW_EF_SEARCH = 100
HNSW_MAX_SCAN_TUPLES = 40_000

# CLIP zero-shot category: minimum probability to call the category known.
CATEGORY_MIN_PROBABILITY = 0.5
# One sentence per category slug of db/seed.py. 'other' catches the rest.
CATEGORY_PROMPTS = {
    "clothing": "a product photo of clothes or shoes",
    "home-kitchen": "a product photo of a home or kitchen item",
    "phone-accessories": "a product photo of a mobile phone accessory",
    "beauty": "a product photo of a cosmetic or beauty item",
    "kids": "a product photo of a toy or an item for children",
    "other": "a picture of something else",
}
# Offers listed when only the category is known (tier 4).
CATEGORY_OFFERS = 20
# Pieces in a priced dozen. Other units count only when the post gives a number.
DOZEN = 12

DEFAULT_THRESHOLDS = Thresholds()
DEFAULT_TEXT_TUNING = TextTuning()
