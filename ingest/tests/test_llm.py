"""The model client against a fake HTTP transport. No network, no real key."""

import json
from decimal import Decimal

import pytest

pytest.importorskip("anthropic")
httpx2 = pytest.importorskip("httpx2")

from lguitou_ingest import llm  # noqa: E402

SCHEMA = {"type": "object", "properties": {}, "additionalProperties": False}


def client(handler, seen):
    def record(request):
        seen.append(request)
        return handler(request)

    return llm.AnthropicClient(
        "synthetic-key",
        http_client=httpx2.Client(transport=httpx2.MockTransport(record)),
    )


def message(stop_reason="end_turn", text='{"items": []}'):
    def handler(request):
        return httpx2.Response(
            200,
            json={
                "id": "msg_synthetic",
                "type": "message",
                "role": "assistant",
                "model": llm.MODEL,
                "content": [{"type": "text", "text": text}],
                "stop_reason": stop_reason,
                "stop_sequence": None,
                "usage": {"input_tokens": 900, "output_tokens": 40},
            },
        )

    return handler


def test_the_request_and_the_answer(monkeypatch):
    # Whatever the machine has configured is not used.
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://elsewhere.invalid")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "another-key")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "another-token")
    seen = []

    reply = client(message(), seen).extract("rules", "<post>x</post>", SCHEMA)

    assert reply == llm.Answer('{"items": []}', 900, 40, "end_turn")
    request = seen[0]
    assert str(request.url) == "https://api.anthropic.com/v1/messages"
    # This SDK version sends the API key as a bearer credential.
    assert request.headers["authorization"] == "Bearer synthetic-key"
    assert "x-api-key" not in request.headers
    assert not any("another" in value for value in request.headers.values())
    body = json.loads(request.content)
    assert body == {
        "model": "claude-haiku-5-5",
        "max_tokens": llm.MAX_OUTPUT_TOKENS,
        "system": "rules",
        "messages": [{"role": "user", "content": "<post>x</post>"}],
        "thinking": {"type": "disabled"},
        "output_config": {"format": {"type": "json_schema", "schema": SCHEMA}},
    }


@pytest.mark.parametrize("stop_reason", ["max_tokens", "refusal"])
def test_an_unfinished_answer_has_no_text_but_keeps_its_cost(stop_reason):
    reply = client(message(stop_reason), []).extract("s", "t", SCHEMA)

    assert reply.text is None
    assert (reply.input_tokens, reply.output_tokens) == (900, 40)


@pytest.mark.parametrize(
    ("status", "billed"), [(401, False), (400, False), (429, False), (500, True)]
)
def test_errors_keep_the_request_out_of_the_message(monkeypatch, status, billed):
    monkeypatch.setattr("time.sleep", lambda seconds: None)

    def handler(request):
        return httpx2.Response(
            status,
            headers={"retry-after-ms": "1"},
            json={"type": "error", "error": {"type": "x", "message": "POST BODY HERE"}},
        )

    with pytest.raises(llm.LLMUnavailable) as error:
        client(handler, []).extract("s", "secret post", SCHEMA)

    assert error.value.may_be_billed is billed
    assert error.value.transient is (status >= 500)
    assert f"HTTP {status}" in str(error.value)
    assert "POST BODY HERE" not in str(error.value)


def test_a_network_failure(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda seconds: None)

    def handler(request):
        raise httpx2.ConnectError("down", request=request)

    with pytest.raises(llm.LLMUnavailable) as error:
        client(handler, []).extract("s", "t", SCHEMA)

    assert error.value.may_be_billed is True and error.value.transient is True


def test_an_empty_key_is_refused():
    with pytest.raises(ValueError):
        llm.AnthropicClient("")


def gemini(handler, seen):
    def record(request):
        seen.append(request)
        return handler(request)

    return llm.GeminiClient(
        "synthetic-gemini-key",
        http_client=httpx2.Client(transport=httpx2.MockTransport(record)),
    )


def candidate(finish="STOP", text='{"items": []}', thoughts=0):
    def handler(request):
        return httpx2.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": text}]}, "finishReason": finish}
                ],
                "usageMetadata": {
                    "promptTokenCount": 900,
                    "candidatesTokenCount": 40,
                    "thoughtsTokenCount": thoughts,
                },
            },
        )

    return handler


def test_gemini_request_and_answer():
    seen = []

    reply = gemini(candidate(thoughts=10), seen).extract("rules", "<post>x</post>", SCHEMA)

    assert reply == llm.Answer('{"items": []}', 900, 50, "STOP")
    request = seen[0]
    assert str(request.url) == (
        f"https://generativelanguage.googleapis.com/v1beta/models/{llm.GEMINI_MODEL}:generateContent"
    )
    assert request.headers["x-goog-api-key"] == "synthetic-gemini-key"
    assert "synthetic-gemini-key" not in str(request.url)
    body = json.loads(request.content)
    assert body["systemInstruction"] == {"parts": [{"text": "rules"}]}
    assert body["contents"] == [{"role": "user", "parts": [{"text": "<post>x</post>"}]}]
    config = body["generationConfig"]
    assert config["responseMimeType"] == "application/json"
    assert config["responseJsonSchema"] == SCHEMA
    assert config["maxOutputTokens"] == llm.MAX_OUTPUT_TOKENS
    assert config["thinkingConfig"] == {"thinkingLevel": "minimal"}


@pytest.mark.parametrize("finish", ["MAX_TOKENS", "SAFETY"])
def test_gemini_unfinished_answer_keeps_its_cost(finish):
    reply = gemini(candidate(finish), []).extract("s", "t", SCHEMA)

    assert reply.text is None
    assert (reply.input_tokens, reply.output_tokens) == (900, 40)


@pytest.mark.parametrize(
    ("status", "billed"), [(401, False), (400, False), (429, False), (503, True)]
)
def test_gemini_errors_keep_the_request_out_of_the_message(status, billed):
    def handler(request):
        return httpx2.Response(status, json={"error": {"message": "POST BODY HERE"}})

    with pytest.raises(llm.LLMUnavailable) as error:
        gemini(handler, []).extract("s", "secret post", SCHEMA)

    assert error.value.may_be_billed is billed
    assert error.value.transient is (status >= 500)
    assert "POST BODY HERE" not in str(error.value)


def test_gemini_network_failure():
    def handler(request):
        raise httpx2.ConnectError("down", request=request)

    with pytest.raises(llm.LLMUnavailable) as error:
        gemini(handler, []).extract("s", "t", SCHEMA)

    assert error.value.may_be_billed is True and error.value.transient is True


def test_gemini_empty_key_and_unknown_model_are_refused():
    with pytest.raises(ValueError):
        llm.GeminiClient("")
    with pytest.raises(ValueError):
        llm.GeminiClient("k", model="gemini-unpriced")


def test_provider_choice():
    assert isinstance(llm.make_client("gemini", "k"), llm.GeminiClient)
    assert isinstance(llm.make_client("anthropic", "k"), llm.AnthropicClient)
    with pytest.raises(ValueError):
        llm.make_client("other", "k")


def test_gemini_cost():
    assert llm.cost_usd(llm.GEMINI_MODEL, 1_000_000, 1_000_000) == Decimal("2.80")


def test_cost():
    assert llm.cost_usd(llm.MODEL, 1_000_000, 1_000_000) == Decimal("0.60")
    assert llm.cost_usd(llm.MODEL, 1097, 390) == Decimal("0.0003047")


def test_gemini_calls_are_spaced(monkeypatch):
    clock = [100.0]
    slept = []
    monkeypatch.setattr(llm.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(llm.time, "sleep", slept.append)
    client = llm.GeminiClient("k", http_client=object(), min_interval_s=4.5)

    client._pace()
    clock[0] += 1.5
    client._pace()
    clock[0] += 10
    client._pace()

    assert slept == [3.0]
