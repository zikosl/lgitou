"""Probe Gemini with the real extraction schema and a synthetic post.

    py -3.12 -S scripts/venv_run.py scripts.gemini_probe [MODEL]

Sends variants of the request to find which field is refused. No real post text is
sent, so the error body is safe to print.
"""

import os
import sys
import time

import httpx2

from lguitou_api import config  # noqa: F401  (loads .env)
from lguitou_ingest import answer as answers
from lguitou_ingest import llm

TEXT = "<post>\nsac a main 1200 DA la piece, minimum 6\n</post>"
CATEGORIES = ["electronics", "beauty", "home", "fashion", "toys", "tools", "other"]
PACE_S = 5  # free tier: 15 requests per minute


def main(argv: list[str]) -> int:
    key = os.environ["GEMINI_API_KEY"]
    model = argv[0] if argv else llm.GEMINI_MODEL
    schema = answers.schema(CATEGORIES)
    full = {
        "maxOutputTokens": llm.MAX_OUTPUT_TOKENS,
        "responseMimeType": "application/json",
        "responseJsonSchema": schema,
        "thinkingConfig": {"thinkingBudget": 0},
    }
    base = {k: v for k, v in full.items() if k != "thinkingConfig"}
    variants = {
        "budget0": full,
        "default": base,
        "minimal": {**base, "thinkingConfig": {"thinkingLevel": "minimal"}},
    }
    for name, config_ in variants.items():
        time.sleep(PACE_S)
        response = httpx2.post(
            f"{llm.GEMINI_URL}/models/{model}:generateContent",
            headers={"x-goog-api-key": key},
            json={
                "systemInstruction": {"parts": [{"text": answers.SYSTEM_PROMPT}]},
                "contents": [{"role": "user", "parts": [{"text": TEXT}]}],
                "generationConfig": config_,
            },
            timeout=60,
        )
        shown = response.text[:600].replace(key, "***").replace("\n", " ")
        usage = response.json().get("usageMetadata") if response.status_code == 200 else shown
        print(model, name, response.status_code, usage)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
