"""Gemini extraction on a sample of collected posts, to be checked by a person.

    py -3.12 -S scripts/venv_run.py scripts.extraction_report [posts]

Reads the database, writes nothing there. Only the masked text leaves the machine.
data/eval/extraction.jsonl gets one line per post (masked text and the answer);
contacts are read here, never sent: only their counts are written. The spend of
all runs is kept in data/eval/extraction_spend.txt and never passes CAP_USD.
"""

import json
import os
import random
import re
import sys
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

CAP_USD = Decimal("0.80")
# No call is started unless this much is left (a long post with a long answer
# costs a few thousandths of a dollar).
ONE_CALL_USD = Decimal("0.02")
MAX_CHARS = 6000
SEED = 7
OUT = Path(__file__).resolve().parents[1] / "data" / "eval"
# Nine digits or more, spaced or dotted: what a phone number looks like.
LONG_NUMBER = re.compile(r"(?:\d[ .\-]?){8,}\d")


def may_call(spent: Decimal) -> bool:
    return spent + ONE_CALL_USD <= CAP_USD


def spread(rows: list[tuple], wanted: int, rng: random.Random) -> list[tuple]:
    """``wanted`` rows, taken in turn from each channel (first column)."""
    channels: dict = {}
    for row in rows:
        channels.setdefault(row[0], []).append(row)
    piles = [rng.sample(pile, len(pile)) for _, pile in sorted(channels.items())]
    picked: list[tuple] = []
    while len(picked) < wanted and any(piles):
        for pile in piles:
            if pile and len(picked) < wanted:
                picked.append(pile.pop())
    return picked


def main(argv: list[str]) -> int:
    import psycopg

    from lguitou_api import config
    from lguitou_ingest import answer as answers
    from lguitou_ingest import llm
    from lguitou_ingest.masking import has_readable_mobile, mask_for_llm

    wanted = int(argv[0]) if argv else 50
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        print("extraction_report: no GEMINI_API_KEY, skipped")
        return 0
    client = llm.make_client("gemini", key)

    with psycopg.connect(config.database_url()) as conn:
        categories = [r[0] for r in conn.execute("SELECT slug FROM categories ORDER BY slug")]
        rows = conn.execute(
            "SELECT c.username, p.id, p.body FROM raw_posts p "
            "JOIN channels c ON c.id = p.channel_id "
            "WHERE length(trim(coalesce(p.body, ''))) >= 15 ORDER BY p.id"
        ).fetchall()
    posts = spread(rows, wanted, random.Random(SEED))

    OUT.mkdir(parents=True, exist_ok=True)
    ledger = OUT / "extraction_spend.txt"
    spent = Decimal(ledger.read_text().strip()) if ledger.exists() else Decimal(0)
    schema = answers.schema(categories)
    counts = dict(sent=0, valid=0, failed=0, held_back=0)
    with open(OUT / "extraction.jsonl", "w", encoding="utf-8") as out:
        for channel, post_id, body in posts:
            if not may_call(spent):
                print("extraction_report: spend cap reached")
                break
            masked = mask_for_llm(body[:MAX_CHARS])
            if not masked.text.strip() or has_readable_mobile(masked.text):
                counts["held_back"] += 1
                continue
            text = "<post>\n{}\n</post>".format(
                re.sub(r"(?i)</?\s*post\s*>", " ", masked.text)
            )
            line = {
                "post": post_id,
                "channel": channel,
                "text": masked.text,
                "phones": len(masked.contacts.phones),
                "handles": len(masked.contacts.handles),
                "links": len(masked.contacts.links),
                "long_numbers_left": len(LONG_NUMBER.findall(masked.text)),
            }
            counts["sent"] += 1
            try:
                reply = client.extract(answers.SYSTEM_PROMPT, text, schema)
                spent += llm.cost_usd(client.model, reply.input_tokens, reply.output_tokens)
                ledger.write_text(str(spent))
                if reply.text is None:
                    raise ValueError(f"unfinished: {reply.stop_reason}")
                result = answers.read_answer(reply.text, text, categories)
            except (llm.LLMUnavailable, ValueError, KeyError, TypeError) as error:
                counts["failed"] += 1
                line["error"] = type(error).__name__
            else:
                counts["valid"] += 1
                line["items"] = [asdict(item) for item in result.items]
                line["rejected_prices"] = result.rejected_prices
                line["rejected_quantities"] = result.rejected_quantities
            out.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")
    print(f"extraction_report: model={client.model} {counts} spent_total_usd={spent:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
