"""Search by name: Arabic, French or Latin Darija (docs/search.md).

Each typed word, or known expression, is a concept. Three engines look for it in
offer titles: full text (the word and its synonyms), the phonetic key, and
trigram similarity for misspellings. Their ranks are merged with Reciprocal Rank
Fusion. The two vector engines (bge-m3, multilingual CLIP) come after Gate 1
(docs/decisions/0005). Tuned on synthetic data only.

Tiers: 1 every concept found, 2 some only by resemblance, 3 half of the concepts
or more, the first one included, 4 a category listing, 5 nothing.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

import psycopg

from lguitou_api.search import results, settings
from lguitou_api.search.normalize import normalize, phonetic_key

# Words that say nothing about the product.
_STOPWORDS = frozenset(
    normalize(
        "و في من مع تاع نتاع لي على de la le les des du pour avec et en un une the for"
    ).split()
)
_LONGEST_TERM = 4


class EmptyQuery(ValueError):
    """Nothing to search for."""


@dataclass(frozen=True)
class Filters:
    wilaya: int | None = None
    category: str | None = None
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    # Posted in the last N days.
    days: int | None = None

    def keeps(self, offer: results.Offer) -> bool:
        """Every filter but the category, which the queries apply."""
        if self.wilaya is not None and offer.wilaya_code != self.wilaya:
            return False
        if self.min_price is not None or self.max_price is not None:
            if offer.price_dzd is None:
                return False
            if self.min_price is not None and offer.price_dzd < self.min_price:
                return False
            if self.max_price is not None and offer.price_dzd > self.max_price:
                return False
        return self.days is None or offer.age_days < self.days


@dataclass(frozen=True)
class Concept:
    # As typed, normalised.
    typed: str
    # The typed form and its synonyms.
    terms: tuple[str, ...]
    known: bool


def concepts(query: str, synonyms: dict[str, tuple[str, ...]]) -> list[Concept]:
    """Split a query, keeping known expressions of several words together.

    A word that is not in the table but sounds like a term of it ("shanta" for
    "chanta") gets that term's synonyms.
    """
    words = normalize(query[: settings.MAX_QUERY_LENGTH]).split()
    sounds: dict[str, set[str]] = {}
    for term, terms in synonyms.items():
        key = phonetic_key(term)
        if len(key) >= settings.DEFAULT_TEXT_TUNING.phonetic_min_length:
            sounds.setdefault(key, set()).update(terms)
    found: list[Concept] = []
    position = 0
    while position < len(words):
        for size in range(min(_LONGEST_TERM, len(words) - position), 0, -1):
            typed = " ".join(words[position : position + size])
            if typed in synonyms:
                found.append(Concept(typed, synonyms[typed], True))
                break
        else:
            size = 1
            typed = words[position]
            useful = typed not in _STOPWORDS and (len(typed) > 1 or typed.isdigit())
            if useful:
                alike = sounds.get(phonetic_key(typed), set()) - {typed}
                found.append(Concept(typed, (typed, *sorted(alike)), False))
        position += size
    unique = {concept.typed: concept for concept in found}
    return list(unique.values())[: settings.DEFAULT_TEXT_TUNING.max_concepts]


def load_synonyms(conn: psycopg.Connection) -> dict[str, tuple[str, ...]]:
    """term -> every term of its groups, the term included."""
    rows = conn.execute(
        "SELECT a.term_norm, array_agg(DISTINCT b.term_norm ORDER BY b.term_norm) "
        "FROM synonyms a JOIN synonyms b ON b.group_no = a.group_no "
        "GROUP BY a.term_norm"
    )
    return {term: tuple(terms) for term, terms in rows}


# --- Engines ------------------------------------------------------------------

_CANDIDATES = """
    FROM offers o JOIN channels c ON c.id = o.channel_id
    WHERE o.status = 'active' AND c.status = ANY (%(statuses)s)
        AND o.posted_at > now() - make_interval(days => %(max_age)s)
        AND (%(wilaya)s::int IS NULL
            OR coalesce(o.wilaya_code, c.wilaya_code) = %(wilaya)s::int)
        AND (%(category)s::text IS NULL OR coalesce(o.category_id, c.category_id)
            = (SELECT id FROM categories WHERE slug = %(category)s::text))
        AND (%(min_price)s::numeric IS NULL OR o.price_dzd >= %(min_price)s::numeric)
        AND (%(max_price)s::numeric IS NULL OR o.price_dzd <= %(max_price)s::numeric)
        AND (%(days)s::int IS NULL
            OR o.posted_at > now() - make_interval(days => %(days)s::int))
"""

_FULL_TEXT = f"""
    SELECT o.id {_CANDIDATES}
        AND o.search_tsv @@ to_tsquery('simple', %(tsquery)s)
    ORDER BY ts_rank(o.search_tsv, to_tsquery('simple', %(tsquery)s)) DESC,
        o.posted_at DESC, o.id DESC
    LIMIT %(limit)s
"""

_PHONETIC = f"""
    SELECT o.id {_CANDIDATES}
        AND (' ' || o.phonetic_key || ' ') LIKE ANY (%(patterns)s)
    ORDER BY o.posted_at DESC, o.id DESC
    LIMIT %(limit)s
"""

# <% uses the trigram index with the threshold set for the transaction.
_TRIGRAM = f"""
    SELECT o.id {_CANDIDATES}
        AND %(word)s <%% o.title_norm
    ORDER BY word_similarity(%(word)s, o.title_norm) DESC, o.posted_at DESC, o.id DESC
    LIMIT %(limit)s
"""


def _tsquery(terms: Sequence[str]) -> str:
    """Words are letters and digits only (normalize): safe inside a tsquery."""
    parts = []
    for term in terms:
        words = re.findall(r"[^\W_]+", term)
        if len(words) == 1:
            # A longer word also finds its plural and other endings.
            prefix = ":*" if len(words[0]) >= 4 else ""
            parts.append(words[0] + prefix)
        elif words:
            parts.append("(" + " <-> ".join(words) + ")")
    return " | ".join(parts)


def _patterns(terms: Sequence[str]) -> list[str]:
    shortest = settings.DEFAULT_TEXT_TUNING.phonetic_min_length
    keys = {phonetic_key(term) for term in terms}
    return [f"% {key} %" for key in sorted(keys) if len(key.replace(" ", "")) >= shortest]


def _engines(
    conn: psycopg.Connection, concept: Concept, values: dict
) -> tuple[list[list[int]], list[int]]:
    """(ranked ids of the sure engines, ranked ids found by resemblance)."""
    tuning = settings.DEFAULT_TEXT_TUNING
    sure = []
    tsquery = _tsquery(concept.terms)
    if tsquery:
        sure.append(
            [r[0] for r in conn.execute(_FULL_TEXT, {**values, "tsquery": tsquery})]
        )
    patterns = _patterns(concept.terms)
    if patterns:
        sure.append(
            [r[0] for r in conn.execute(_PHONETIC, {**values, "patterns": patterns})]
        )
    similar: list[int] = []
    if len(concept.typed) >= tuning.fuzzy_min_length and not concept.typed.isdigit():
        threshold = (
            tuning.fuzzy_known_word if concept.known else tuning.fuzzy_unknown_word
        )
        with conn.transaction():
            conn.execute(
                "SELECT set_config('pg_trgm.word_similarity_threshold', %s, true)",
                (str(threshold),),
            )
            similar = [
                r[0] for r in conn.execute(_TRIGRAM, {**values, "word": concept.typed})
            ]
    return sure, similar


def match_offers(
    conn: psycopg.Connection, wanted: Sequence[Concept], filters: Filters
) -> dict[int, tuple[results.Tier, float]]:
    """offer id -> (tier, fused score)."""
    tuning = settings.DEFAULT_TEXT_TUNING
    values = {
        "statuses": list(settings.VISIBLE_CHANNEL_STATUSES),
        "max_age": settings.MAX_AGE_DAYS,
        "wilaya": filters.wilaya,
        "category": filters.category,
        "min_price": filters.min_price,
        "max_price": filters.max_price,
        "days": filters.days,
        "limit": tuning.candidates_per_query,
    }
    score: dict[int, float] = {}
    sure_found: list[set[int]] = []
    any_found: list[set[int]] = []
    for concept in wanted:
        sure, similar = _engines(conn, concept, values)
        for ranking in (*sure, similar):
            for rank, offer in enumerate(ranking, start=1):
                score[offer] = score.get(offer, 0.0) + 1 / (tuning.rrf_k + rank)
        sure_found.append({offer for ranking in sure for offer in ranking})
        any_found.append(sure_found[-1] | set(similar))

    matches = {}
    for offer, value in score.items():
        found = [offer in ids for ids in any_found]
        if all(found):
            by_resemblance = any(offer not in ids for ids in sure_found)
            tier = (
                results.Tier.VERY_CLOSE if by_resemblance else results.Tier.SAME_PRODUCT
            )
        elif found[0] and sum(found) * 2 >= len(found):
            tier = results.Tier.SIMILAR
        else:
            continue
        matches[offer] = (tier, value)
    return matches


def _boosted(offer: results.Offer, score: float) -> float:
    tuning = settings.DEFAULT_TEXT_TUNING
    if offer.age_days < tuning.fresh_boost_days:
        score *= 1 + tuning.boost_fresh
    if offer.price_dzd is not None:
        score *= 1 + tuning.boost_has_price
    if offer.verified:
        score *= 1 + tuning.boost_verified
    return score


def named_category(conn: psycopg.Connection, wanted: Sequence[Concept]) -> str | None:
    """The category the query names, if it names one."""
    typed = {concept.typed for concept in wanted}
    for slug, *names in conn.execute(
        "SELECT slug, name_ar, name_fr FROM categories WHERE slug <> 'other' ORDER BY id"
    ):
        if typed & {normalize(name) for name in names}:
            return slug
    return None


def _category_page(
    conn: psycopg.Connection, category: str | None, filters: Filters
) -> results.Results:
    listed = results.category_results(conn, category)
    groups = [
        group.with_offers(tuple(o for o in group.offers if filters.keeps(o)))
        for group in listed.groups
    ]
    return results.page([g for g in groups if g.offers], category)


def text_results(
    conn: psycopg.Connection, query: str, filters: Filters = Filters()
) -> results.Results:
    """The result page of a search by name. Raises EmptyQuery."""
    wanted = concepts(query, load_synonyms(conn))
    if not wanted:
        raise EmptyQuery("no word to search for")
    matches = match_offers(conn, wanted, filters)
    groups = []
    if matches:
        matched = results.fetch_offers(conn, offers=list(matches))
        products = sorted({o.product_id for o in matched if o.product_id is not None})
        everything = results.fetch_offers(conn, products, list(matches))
        for (kind, number), members in results.grouped(everything).items():
            scored = [
                (matches[o.id][0], _boosted(o, matches[o.id][1]))
                for o in members
                if o.id in matches
            ]
            offers = results.listed(kind, [o for o in members if filters.keeps(o)])
            if scored and offers:
                groups.append(
                    results.Group(
                        min(tier for tier, _ in scored),
                        number if kind == "product" else None,
                        None,
                        offers,
                        max(value for _, value in scored),
                    )
                )
    if groups:
        return results.page(groups)
    return _category_page(
        conn, filters.category or named_category(conn, wanted), filters
    )
