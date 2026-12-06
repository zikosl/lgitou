"""Try the Gemini extractor on data/sample/posts.jsonl. No database writes.

    py -3.12 -S scripts/venv_run.py scripts.gemini_sample [max_posts]

Reads GEMINI_API_KEY from .env (never printed). Prints counts only, no post text.
Stops when the spend reaches CAP_USD.
"""

import json
import os
import re
import sys
from decimal import Decimal
from pathlib import Path

from lguitou_api import config  # noqa: F401  (loads .env)
from lguitou_ingest import answer as answers
from lguitou_ingest import llm
from lguitou_ingest.masking import has_readable_mobile, mask_for_llm

CAP_USD = Decimal("0.25")
CATEGORIES = ["electronics", "beauty", "home", "fashion", "toys", "tools", "other"]


def main(argv: list[str]) -> int:
    limit = int(argv[0]) if argv else 30
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        print("gemini_sample: no GEMINI_API_KEY", file=sys.stderr)
        return 1
    client = llm.make_client("gemini", key)
    path = Path(__file__).resolve().parents[1] / "data" / "sample" / "posts.jsonl"
    posts = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    schema = answers.schema(CATEGORIES)
    stats = dict(sent=0, answered=0, valid=0, with_items=0, unfinished=0, failed=0)
    spent = Decimal(0)
    stop_reasons: dict[str, int] = {}
    for post in posts[:limit]:
        masked = mask_for_llm(post["body"][:6000])
        if not masked.text.strip() or has_readable_mobile(masked.text):
            continue
        body = re.sub(r"(?i)</?\s*post\s*>", " ", masked.text)
        text = f"<post>\n{body}\n</post>"
        if spent >= CAP_USD:
            print("gemini_sample: spend cap reached")
            break
        stats["sent"] += 1
        try:
            reply = client.extract(answers.SYSTEM_PROMPT, text, schema)
        except llm.LLMUnavailable as error:
            stats["failed"] += 1
            stop_reasons[str(error)] = stop_reasons.get(str(error), 0) + 1
            continue
        spent += llm.cost_usd(client.model, reply.input_tokens, reply.output_tokens)
        stop_reasons[reply.stop_reason] = stop_reasons.get(reply.stop_reason, 0) + 1
        if reply.text is None:
            stats["unfinished"] += 1
            continue
        stats["answered"] += 1
        try:
            result = answers.read_answer(reply.text, text, CATEGORIES)
        except (ValueError, KeyError, TypeError) as error:
            stop_reasons[f"invalid:{type(error).__name__}"] = (
                stop_reasons.get(f"invalid:{type(error).__name__}", 0) + 1
            )
            continue
        stats["valid"] += 1
        stats["with_items"] += bool(result.items)
    print(f"gemini_sample: model={client.model} {stats} spent_usd={spent:.6f}")
    print(f"gemini_sample: outcomes={stop_reasons}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
