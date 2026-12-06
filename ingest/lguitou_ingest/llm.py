"""The only door to a language model. Callers send masked text, nothing else.

Needs the "llm" extra (the official anthropic package), imported on first use.
"""

import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

MODEL = "claude-haiku-5-5"
# USD per million tokens (input, output), prompts up to 100,000 tokens.
# Source: platform.claude.com/docs/en/about-claude/pricing, read 2026-11-30.
PRICES = {MODEL: (Decimal("0.10"), Decimal("0.50"))}
MAX_OUTPUT_TOKENS = 2048
API_URL = "https://api.anthropic.com"

GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta"
# USD per million tokens (input, output incl. thinking), standard paid tier.
# Source: ai.google.dev/gemini-api/docs/pricing (redirects to aistudio.google.com/docs/pricing),
# read 2026-12-02 (verbatim). gemini-2.5-flash-lite answers 404 for new keys: not listed.
PRICES[GEMINI_MODEL] = (Decimal("0.30"), Decimal("2.50"))
# Free tier: 15 requests per minute (429 body, 2026-12-06).
GEMINI_MIN_INTERVAL_S = 4.5
PROVIDERS = ("anthropic", "gemini")


class LLMUnavailable(RuntimeError):
    """No answer. The post stays pending for another run."""

    def __init__(self, reason: str, *, may_be_billed: bool, transient: bool = False):
        super().__init__(reason)
        # False only when the request was refused before any work was done.
        self.may_be_billed = may_be_billed
        # A server (5xx) or network failure: counted against the post, retried once.
        self.transient = transient


@dataclass(frozen=True)
class Answer:
    # None when the model stopped before finishing (refusal, token limit).
    text: str | None
    input_tokens: int
    output_tokens: int
    stop_reason: str


class LLMClient(Protocol):
    model: str

    def extract(self, system: str, text: str, schema: dict) -> Answer: ...


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> Decimal:
    price_in, price_out = PRICES[model]
    return (price_in * input_tokens + price_out * output_tokens) / 1_000_000


class AnthropicClient:
    model = MODEL

    def __init__(self, api_key: str, *, http_client=None):
        import anthropic

        if not api_key:
            raise ValueError("empty API key")
        # Key and address are explicit: nothing is picked up from the machine.
        self._client = anthropic.Anthropic(
            api_key=api_key,
            base_url=API_URL,
            timeout=60.0,
            max_retries=2,
            open_telemetry=False,
            http_client=http_client,
        )

    def extract(self, system: str, text: str, schema: dict) -> Answer:
        import anthropic

        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=system,
                messages=[{"role": "user", "content": text}],
                # Copying fields needs no reasoning, and reasoning is billed.
                thinking={"type": "disabled"},
                output_config={"format": {"type": "json_schema", "schema": schema}},
            )
        except anthropic.APIStatusError as error:
            # The error body can quote the request: only the status is kept.
            raise LLMUnavailable(
                f"{type(error).__name__} (HTTP {error.status_code})",
                may_be_billed=error.status_code >= 500,
                transient=error.status_code >= 500,
            ) from None
        except anthropic.APIError as error:
            raise LLMUnavailable(
                type(error).__name__,
                may_be_billed=True,
                # Timeouts are connection errors too.
                transient=isinstance(error, anthropic.APIConnectionError),
            ) from None

        finished = response.stop_reason == "end_turn"
        answer = "".join(b.text for b in response.content if b.type == "text")
        return Answer(
            text=answer if finished else None,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            stop_reason=str(response.stop_reason),
        )


class GeminiClient:
    """Same contract as AnthropicClient, over the Gemini generateContent REST API."""

    def __init__(
        self,
        api_key: str,
        *,
        model: str = GEMINI_MODEL,
        http_client=None,
        min_interval_s: float = 0.0,
    ):
        import httpx2

        if not api_key:
            raise ValueError("empty API key")
        if model not in PRICES:
            raise ValueError(f"no known price for {model}")
        self.model = model
        self._min_interval_s = min_interval_s
        self._last_call: float | None = None
        self._http = http_client or httpx2.Client(timeout=60.0)
        # The key travels in a header, never in the URL (URLs end up in logs).
        self._headers = {"x-goog-api-key": api_key, "content-type": "application/json"}

    def extract(self, system: str, text: str, schema: dict) -> Answer:
        import httpx2

        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": text}]}],
            "generationConfig": {
                "maxOutputTokens": MAX_OUTPUT_TOKENS,
                "responseMimeType": "application/json",
                "responseJsonSchema": schema,
                # Copying fields needs no reasoning, and reasoning is billed.
                # Gemini 3 refuses thinkingBudget 0 (HTTP 400, probed 2026-12-06).
                "thinkingConfig": {"thinkingLevel": "minimal"},
            },
        }
        url = f"{GEMINI_URL}/models/{self.model}:generateContent"
        self._pace()
        try:
            response = self._http.post(url, headers=self._headers, json=body)
        except httpx2.HTTPError as error:
            raise LLMUnavailable(
                type(error).__name__, may_be_billed=True, transient=True
            ) from None
        if response.status_code >= 400:
            # The error body can quote the request: only the status is kept.
            raise LLMUnavailable(
                f"GeminiError (HTTP {response.status_code})",
                may_be_billed=response.status_code >= 500,
                transient=response.status_code >= 500,
            )
        data = response.json()
        usage = data.get("usageMetadata") or {}
        candidates = data.get("candidates") or []
        candidate = candidates[0] if candidates else {}
        reason = candidate.get("finishReason") or (
            "blocked" if data.get("promptFeedback", {}).get("blockReason") else "none"
        )
        parts = (candidate.get("content") or {}).get("parts") or []
        answer = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        return Answer(
            text=answer if reason == "STOP" and answer else None,
            input_tokens=int(usage.get("promptTokenCount", 0)),
            # Thinking tokens are billed as output.
            output_tokens=int(usage.get("candidatesTokenCount", 0))
            + int(usage.get("thoughtsTokenCount", 0)),
            stop_reason=reason,
        )

    def _pace(self) -> None:
        if self._last_call is not None:
            wait = self._min_interval_s - (time.monotonic() - self._last_call)
            if wait > 0:
                time.sleep(wait)
        self._last_call = time.monotonic()


def make_client(provider: str, key: str) -> LLMClient:
    if provider == "gemini":
        return GeminiClient(key, min_interval_s=GEMINI_MIN_INTERVAL_S)
    if provider == "anthropic":
        return AnthropicClient(key)
    raise ValueError(f"LLM_PROVIDER must be one of {', '.join(PROVIDERS)}")
