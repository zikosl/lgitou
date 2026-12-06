"""Turn collected posts into offers.

    python -m lguitou_ingest.extract

The queue is raw_posts.status = 'pending', read by one worker.

* Photos without text: one offer with empty fields, without any model.
* Neither text nor photo: skipped.
* Text: read by a model. Only the masked text is sent: contacts are read here.
  With LEGAL_GATE=on (docs/decisions/0005; off by default, 0007), only posts
  published after the channel owner's written agreement are read, others wait.
* Text without a model key: read by local rules (lguitou_ingest.rules). Nothing
  leaves the machine, so the gate does not apply. "--reread" reads those posts
  again, once a key is set or the rules changed.

Spending stops before LLM_BUDGET_USD is passed. Only counts are printed.
"""

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal, InvalidOperation

import psycopg

from lguitou_ingest import answer as answers
from lguitou_ingest import llm, rules
from lguitou_ingest.masking import Contacts, has_readable_mobile, mask_for_llm

LOCK_KEY = 4_917_302_208_447_211_090
OFFER_LIFETIME = timedelta(days=60)
# Telegram messages hold 4096 characters at most.
MAX_INPUT_CHARS = 6000
MAX_PHONES = 3
# Server or network failures a post may meet before it is marked failed: one retry.
MAX_ATTEMPTS = 2
KEY_VARIABLE = "LGUITOU_ANTHROPIC_API_KEY"
GEMINI_KEY_VARIABLE = "GEMINI_API_KEY"
BUDGET_VARIABLE = "LLM_BUDGET_USD"


@dataclass
class Report:
    # Posts read by the model and turned into offers.
    extracted: int = 0
    # Posts read by local rules and turned into offers.
    by_rules: int = 0
    photo_only: int = 0
    skipped: int = 0
    failed: int = 0
    # Text posts left pending: no key, or not covered while the gate is on.
    waiting: int = 0
    # Changed while being read: picked up again by the next run.
    changed: int = 0
    offers: int = 0
    rejected_prices: int = 0
    rejected_quantities: int = 0
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: Decimal = field(default_factory=Decimal)
    # Why model reading stopped early, if it did.
    stopped: str | None = None

    def summary(self) -> str:
        text = (
            f"extracted={self.extracted} by_rules={self.by_rules} "
            f"photo_only={self.photo_only} "
            f"skipped={self.skipped} failed={self.failed} waiting={self.waiting} "
            f"changed={self.changed} offers={self.offers} "
            f"rejected_prices={self.rejected_prices} "
            f"rejected_quantities={self.rejected_quantities} calls={self.calls} "
            f"tokens_in={self.input_tokens} tokens_out={self.output_tokens} "
            f"cost_usd={self.cost_usd:.6f}"
        )
        return f"{text} stopped={self.stopped}" if self.stopped else text


@dataclass(frozen=True)
class Post:
    id: int
    body: str
    content_hash: str
    has_photos: bool
    # May be read: covered by an agreement, or the gate is off.
    agreed: bool


_NEXT = """
    SELECT p.id, coalesce(p.body, ''), p.content_hash,
        EXISTS (SELECT 1 FROM offer_images i WHERE i.raw_post_id = p.id),
        NOT %(gate)s::boolean OR coalesce(p.posted_at >= c.ai_consent_at, false)
    FROM raw_posts p JOIN channels c ON c.id = p.channel_id
    WHERE p.status = 'pending' AND p.id > %(after)s
        AND c.status IN ('active', 'paused')
        AND p.posted_at > now() - %(lifetime)s
    ORDER BY p.id
    LIMIT 100
"""

# Locks the post and its channel, and tells whether what was read is still true.
_STILL = """
    SELECT NOT %(gate)s::boolean OR coalesce(p.posted_at >= c.ai_consent_at, false)
    FROM raw_posts p JOIN channels c ON c.id = p.channel_id
    WHERE p.id = %(post)s AND p.content_hash = %(hash)s AND p.status = 'pending'
        AND c.status IN ('active', 'paused')
    FOR UPDATE OF p FOR SHARE OF c
"""

_UPSERT = """
    INSERT INTO offers (raw_post_id, channel_id, item_no, category_id, title,
        price_dzd, price_unit, units_per_price, min_qty, min_qty_unit, variants,
        wilaya_code, contact_phone, contact_handle, extractor, posted_at, expires_at)
    SELECT p.id, p.channel_id, %(item_no)s,
        (SELECT id FROM categories WHERE slug = %(category)s), %(title)s,
        %(price)s, %(unit)s, %(units)s, %(min_qty)s, %(min_qty_unit)s,
        %(variants)s::jsonb,
        %(wilaya)s, %(phone)s, %(handle)s, %(extractor)s, p.posted_at,
        p.posted_at + %(lifetime)s
    FROM raw_posts p WHERE p.id = %(post)s
    ON CONFLICT (raw_post_id, item_no) DO UPDATE SET
        category_id = excluded.category_id,
        title = excluded.title,
        price_dzd = excluded.price_dzd,
        price_unit = excluded.price_unit,
        units_per_price = excluded.units_per_price,
        min_qty = excluded.min_qty,
        min_qty_unit = excluded.min_qty_unit,
        variants = excluded.variants,
        wilaya_code = excluded.wilaya_code,
        contact_phone = excluded.contact_phone,
        contact_handle = excluded.contact_handle,
        extractor = excluded.extractor,
        posted_at = excluded.posted_at,
        expires_at = excluded.expires_at,
        -- What was computed from the old title is no longer true.
        title_norm = CASE WHEN offers.title IS DISTINCT FROM excluded.title
            THEN NULL ELSE offers.title_norm END,
        phonetic_key = CASE WHEN offers.title IS DISTINCT FROM excluded.title
            THEN NULL ELSE offers.phonetic_key END,
        text_emb = CASE WHEN offers.title IS DISTINCT FROM excluded.title
            THEN NULL ELSE offers.text_emb END,
        -- A hidden or removed offer stays so.
        status = CASE WHEN offers.status IN ('hidden', 'removed')
            THEN offers.status ELSE 'active' END,
        updated_at = now()
    RETURNING id
"""


def _mark(conn: psycopg.Connection, post: int, status: str, error: str | None = None):
    conn.execute(
        "UPDATE raw_posts SET status = %s, processed_at = now(), last_error = %s "
        "WHERE id = %s",
        (status, error, post),
    )


def _still(conn: psycopg.Connection, post: Post, gate: bool = False) -> tuple | None:
    """Lock a post that is still as it was read. ``row[0]``: it may be read."""
    values = {"post": post.id, "hash": post.content_hash, "gate": gate}
    return conn.execute(_STILL, values).fetchone()


def _write(
    conn: psycopg.Connection,
    post: Post,
    items: tuple[answers.Item, ...],
    contacts: Contacts,
    extractor: str | None,
) -> None:
    """Replace the offers of a post. The caller holds the transaction and lock."""
    others = (*contacts.handles, *contacts.links)
    offers: list[int] = []
    for number, item in enumerate(items):
        variants = {
            key: list(values)
            for key, values in (("colors", item.colors), ("sizes", item.sizes))
            if values
        }
        offer = conn.execute(
            _UPSERT,
            {
                "post": post.id,
                "item_no": number,
                "category": item.category,
                "title": item.title,
                "price": item.price_dzd,
                "unit": item.price_unit,
                "units": item.units_per_price,
                "min_qty": item.min_qty,
                "min_qty_unit": item.min_qty_unit,
                "variants": json.dumps(variants, ensure_ascii=False),
                "wilaya": item.wilaya_code,
                "phone": ", ".join(contacts.phones[:MAX_PHONES]) or None,
                "handle": others[0] if others else None,
                "extractor": extractor,
                "lifetime": OFFER_LIFETIME,
            },
        ).fetchone()[0]
        offers.append(offer)
    conn.execute(
        "DELETE FROM offers WHERE raw_post_id = %s AND item_no >= %s",
        (post.id, len(items)),
    )
    _link_photos(conn, post.id, offers)


def _link_photos(conn: psycopg.Connection, post: int, offers: list[int]) -> None:
    """Give each photo of a post to the offer it shows, when that can be told.

    One offer takes every photo. An album with exactly one photo per offer is
    taken in order. Otherwise no photo is given to any offer: a photo shown with
    the price of another product is worse than a missing one.
    """
    conn.execute(
        "UPDATE offer_images SET offer_id = %s WHERE raw_post_id = %s",
        (offers[0] if len(offers) == 1 else None, post),
    )
    if len(offers) < 2:
        return
    photos = conn.execute(
        "SELECT id FROM offer_images WHERE raw_post_id = %s ORDER BY image_no", (post,)
    ).fetchall()
    if len(photos) != len(offers):
        return
    for (photo,), offer in zip(photos, offers, strict=True):
        conn.execute("UPDATE offer_images SET offer_id = %s WHERE id = %s", (offer, photo))


def _without_text(conn: psycopg.Connection, post: Post, report: Report) -> None:
    items = (answers.Item(),) if post.has_photos else ()
    with conn.transaction():
        if _still(conn, post) is None:
            report.changed += 1
            return
        _write(conn, post, items, Contacts(), None)
        _mark(conn, post.id, "processed" if items else "skipped")
    if items:
        report.photo_only += 1
        report.offers += 1
    else:
        report.skipped += 1


def _worst_cost(model: str, *parts: str) -> Decimal:
    # A token is at least one byte: the byte count is a safe upper bound. The
    # margin covers what the API adds around the request.
    tokens = sum(len(part.encode("utf-8")) for part in parts) + 1000
    return llm.cost_usd(model, tokens, llm.MAX_OUTPUT_TOKENS)


def spent_usd(conn: psycopg.Connection) -> Decimal:
    return conn.execute("SELECT coalesce(sum(cost_usd), 0) FROM llm_usage").fetchone()[0]


def _call(
    conn: psycopg.Connection,
    client: llm.LLMClient,
    post: Post,
    text: str,
    schema: dict,
    budget: Decimal,
    report: Report,
) -> llm.Answer | llm.LLMUnavailable | None:
    """One model call, counted before it is made.

    None: over budget. LLMUnavailable: no answer. Both stop the calls of this run.
    """
    system = answers.SYSTEM_PROMPT
    worst = _worst_cost(client.model, system, text, json.dumps(schema))
    if spent_usd(conn) + worst > budget:
        report.stopped = "budget"
        return None
    usage = conn.execute(
        "INSERT INTO llm_usage (model, raw_post_id, input_tokens, output_tokens, "
        "cost_usd) VALUES (%s, %s, 0, 0, %s) RETURNING id",
        (client.model, post.id, worst),
    ).fetchone()[0]
    try:
        reply = client.extract(system, text, schema)
    except llm.LLMUnavailable as error:
        if not error.may_be_billed:
            conn.execute("DELETE FROM llm_usage WHERE id = %s", (usage,))
        report.stopped = str(error)
        return error
    cost = llm.cost_usd(client.model, reply.input_tokens, reply.output_tokens)
    conn.execute(
        "UPDATE llm_usage SET input_tokens = %s, output_tokens = %s, cost_usd = %s, "
        "settled = true WHERE id = %s",
        (reply.input_tokens, reply.output_tokens, cost, usage),
    )
    report.calls += 1
    report.input_tokens += reply.input_tokens
    report.output_tokens += reply.output_tokens
    report.cost_usd += cost
    return reply


def _fail(conn: psycopg.Connection, post: Post, reason: str, report: Report) -> None:
    with conn.transaction():
        if _still(conn, post) is None:
            report.changed += 1
            return
        _mark(conn, post.id, "failed", reason)
    report.failed += 1


def _unavailable(
    conn: psycopg.Connection, post: Post, error: llm.LLMUnavailable, report: Report
) -> None:
    """Leave the post for another run, or give it up after its retry failed."""
    if error.transient:
        row = conn.execute(
            "UPDATE raw_posts SET extract_attempts = extract_attempts + 1 "
            "WHERE id = %s AND content_hash = %s AND status = 'pending' "
            "RETURNING extract_attempts",
            (post.id, post.content_hash),
        ).fetchone()
        if row is not None and row[0] >= MAX_ATTEMPTS:
            reason = f"no answer after {row[0]} attempts: {error}"
            _fail(conn, post, reason, report)
            return
    report.waiting += 1


def _with_text(
    conn: psycopg.Connection,
    client: llm.LLMClient,
    post: Post,
    categories: list[str],
    budget: Decimal,
    report: Report,
    gate: bool,
) -> None:
    masked = mask_for_llm(post.body[:MAX_INPUT_CHARS])
    if has_readable_mobile(masked.text):
        _fail(conn, post, "not sent: a phone number may be left after masking", report)
        return
    # The post cannot close the tag that marks it as data.
    body = re.sub(r"(?i)</?\s*post\s*>", " ", masked.text)
    schema = answers.schema(categories)
    reply = _call(
        conn, client, post, f"<post>\n{body}\n</post>", schema, budget, report
    )
    if reply is None:
        report.waiting += 1
        return
    if isinstance(reply, llm.LLMUnavailable):
        _unavailable(conn, post, reply, report)
        return
    if reply.text is None:
        _fail(conn, post, f"no complete answer: {reply.stop_reason}", report)
        return
    try:
        result = answers.read_answer(reply.text, body, categories)
    except answers.InvalidAnswer as error:
        _fail(conn, post, f"invalid answer: {error}", report)
        return

    with conn.transaction():
        row = _still(conn, post, gate)
        # The post changed, or the agreement was withdrawn: nothing is kept.
        if row is None or not row[0]:
            report.changed += 1
            return
        _write(conn, post, result.items, masked.contacts, client.model)
        _mark(conn, post.id, "processed" if result.items else "skipped")
    if result.items:
        report.extracted += 1
        report.offers += len(result.items)
    else:
        report.skipped += 1
    report.rejected_prices += result.rejected_prices
    report.rejected_quantities += result.rejected_quantities


def _with_rules(conn: psycopg.Connection, post: Post, report: Report) -> None:
    masked = mask_for_llm(post.body[:MAX_INPUT_CHARS])
    result = rules.read_post(masked.text, has_photos=post.has_photos)
    with conn.transaction():
        if _still(conn, post) is None:
            report.changed += 1
            return
        _write(conn, post, result.items, masked.contacts, rules.NAME)
        _mark(conn, post.id, "processed" if result.items else "skipped")
    if result.items:
        report.by_rules += 1
        report.offers += len(result.items)
    else:
        report.skipped += 1


def requeue_rules(conn: psycopg.Connection) -> int:
    """Put the posts read by local rules back in the queue. Their offers stay.

    Posts a model has read are left alone: reading them again costs money.
    """
    return conn.execute(
        "UPDATE raw_posts p SET status = 'pending', processed_at = NULL "
        "WHERE p.status IN ('processed', 'skipped') AND p.body ~ '\\S' "
        "AND (EXISTS (SELECT 1 FROM offers o WHERE o.raw_post_id = p.id "
        "AND o.extractor = %s) OR (p.status = 'skipped' AND NOT EXISTS "
        "(SELECT 1 FROM llm_usage u WHERE u.raw_post_id = p.id)))",
        (rules.NAME,),
    ).rowcount


def process_pending(
    conn: psycopg.Connection,
    client: llm.LLMClient | None = None,
    *,
    budget_usd: Decimal = Decimal(0),
    limit: int | None = None,
    gate: bool = False,
    use_rules: bool = False,
) -> Report:
    """Treat pending posts. ``conn`` autocommits. ``limit`` caps model calls.

    ``gate``: send only what a written agreement covers (LEGAL_GATE).
    ``use_rules``: without a client, read text posts with local rules.
    """
    report = Report()
    categories = [
        row[0] for row in conn.execute("SELECT slug FROM categories ORDER BY slug")
    ]
    after = 0
    while True:
        rows = conn.execute(
            _NEXT, {"after": after, "lifetime": OFFER_LIFETIME, "gate": gate}
        ).fetchall()
        if not rows:
            return report
        after = rows[-1][0]
        for post in (Post(*row) for row in rows):
            if not post.body.strip():
                _without_text(conn, post, report)
            elif client is None and use_rules:
                _with_rules(conn, post, report)
            elif (
                client is None
                or not post.agreed
                or report.stopped
                or (limit is not None and report.calls >= limit)
            ):
                report.waiting += 1
            else:
                _with_text(conn, client, post, categories, budget_usd, report, gate)


def _budget(environ) -> Decimal:
    try:
        budget = Decimal(environ.get(BUDGET_VARIABLE, "").strip())
    except InvalidOperation:
        budget = Decimal(0)
    if not budget.is_finite() or budget <= 0:
        raise ValueError(f"set {BUDGET_VARIABLE} to the most that may be spent, in USD")
    return budget


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m lguitou_ingest.extract")
    parser.add_argument("--limit", type=int, help="most model calls in this run")
    parser.add_argument(
        "--reread", action="store_true",
        help="read again the posts that local rules have read",
    )
    args = parser.parse_args(argv)

    try:
        from lguitou_api import config

        url = config.database_url()
        gate = config.legal_gate()
        provider = os.environ.get("LLM_PROVIDER", "anthropic").strip().lower()
        if provider not in llm.PROVIDERS:
            raise ValueError(f"LLM_PROVIDER must be one of {', '.join(llm.PROVIDERS)}")
        key_variable = GEMINI_KEY_VARIABLE if provider == "gemini" else KEY_VARIABLE
        key = os.environ.get(key_variable, "").strip()
        client, budget = None, Decimal(0)
        if key:
            budget = _budget(os.environ)
            client = llm.make_client(provider, key)
        with psycopg.connect(url, autocommit=True, connect_timeout=10) as conn:
            if not conn.execute(
                "SELECT pg_try_advisory_lock(%s)", (LOCK_KEY,)
            ).fetchone()[0]:
                print("extract: another run is in progress", file=sys.stderr)
                return 1
            if args.reread:
                print(f"extract: {requeue_rules(conn)} post(s) to read again")
            report = process_pending(
                conn, client, budget_usd=budget, limit=args.limit, gate=gate,
                use_rules=client is None,
            )
    except (ImportError, psycopg.Error, OSError, RuntimeError, ValueError) as error:
        print(f"extract: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    if client is None:
        print(f"extract: no {key_variable}, text posts read by local rules")
    print(f"extract: {report.summary()}")
    return 1 if report.failed or report.stopped else 0


if __name__ == "__main__":
    raise SystemExit(main())
