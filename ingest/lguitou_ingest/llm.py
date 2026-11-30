"""The only door to a language model. Callers send masked text, nothing else.

Needs the "llm" extra (the official anthropic package), imported on first use.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

MODEL = "claude-haiku-5-5"
# USD per million tokens (input, output), prompts up to 100,000 tokens.
# Source: platform.claude.com/docs/en/about-claude/pricing, read 2026-11-30.
PRICES = {MODEL: (Decimal("0.10"), Decimal("0.50"))}
MAX_OUTPUT_TOKENS = 2048
API_URL = "https://api.anthropic.com"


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
