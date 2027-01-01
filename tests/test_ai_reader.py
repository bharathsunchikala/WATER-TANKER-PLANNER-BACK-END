"""Tests for the AI helper (SPEC.md, M8, M9 and S6). The real library is used, but nothing leaves this computer."""

import json

import anthropic
import httpx2
import pytest

from app.ai_reader import AiReader
from app.messages import Meaning


def reader_that_gets(answer, status=200, stop_reason="end_turn", seen=None):
    """An AiReader whose internet connection is replaced by this answer."""

    def reply(request):
        if seen is not None:
            seen.append(json.loads(request.content))
        if status != 200:
            return httpx2.Response(status, json={"type": "error", "error": {"type": "api_error", "message": "no"}})
        thinking = {"type": "thinking", "thinking": "", "signature": "x"}
        text = {"type": "text", "text": answer if isinstance(answer, str) else json.dumps(answer)}
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
            "content": [thinking, text], "stop_reason": stop_reason, "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        })  # fmt: skip

    connection = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(reply))
    return AiReader("test-key", http_client=connection)


def test_m8_the_ai_gives_one_of_the_five_meanings():
    answer = {"meaning": "level", "feet": 4, "litres": None}
    assert reader_that_gets(answer).read("naalugu adugulu unnayi") == Meaning("level", feet=4)
    answer = {"meaning": "arrived", "feet": None, "litres": 5000}
    assert reader_that_gets(answer).read("the lorry brought five thousand") == Meaning("arrived", litres=5000)
    answer = {"meaning": "tap", "feet": None, "litres": None}
    assert reader_that_gets(answer).read("corporation water vachayi") == Meaning("tap")


def test_m8_or_it_does_not_know():
    assert reader_that_gets({"meaning": "unknown", "feet": None, "litres": None}).read("good morning") is None


def test_m8_numbers_that_do_not_belong_are_dropped():
    answer = {"meaning": "booked", "feet": 4, "litres": 5000}
    assert reader_that_gets(answer).read("I called for a tanker") == Meaning("booked")


def test_m8_a_level_without_feet_is_not_a_level():
    assert reader_that_gets({"meaning": "level", "feet": None, "litres": None}).read("half full") is None


def test_m8_the_ai_gets_only_the_message_text():
    seen = []
    reader_that_gets({"meaning": "unknown", "feet": None, "litres": None}, seen=seen).read("naalugu adugulu")
    [request] = seen
    assert request["model"] == "claude-haiku-5-5"
    assert request["messages"] == [{"role": "user", "content": "naalugu adugulu"}]
    assert "metadata" not in request


@pytest.mark.parametrize("status", [400, 401, 402, 429, 500, 529])
def test_m9_an_error_gives_no_answer(status):
    assert reader_that_gets(None, status=status).read("hello") is None


@pytest.mark.parametrize("stop_reason", ["max_tokens", "refusal", "schema_enforcement_failed"])
def test_m9_an_unfinished_answer_is_not_used(stop_reason):
    answer = {"meaning": "tap", "feet": None, "litres": None}
    assert reader_that_gets(answer, stop_reason=stop_reason).read("hello") is None


@pytest.mark.parametrize("answer", ["", "not json", "[]", {"meaning": "party"}, {"meaning": "level", "feet": "four", "litres": None}])
def test_m9_a_strange_answer_is_not_used(answer):
    assert reader_that_gets(answer).read("hello") is None


@pytest.mark.parametrize("body", ["<html>Sorry</html>", "", "{", '{"content": null, "stop_reason": "end_turn"}', "[]"])
def test_m9_a_broken_answer_from_the_service_does_not_crash(body):
    transport = httpx2.MockTransport(lambda request: httpx2.Response(200, text=body, headers={"content-type": "application/json"}))
    assert AiReader("test-key", anthropic.DefaultHttpxClient(transport=transport)).read("hello") is None


def test_m9_without_a_key_there_is_no_ai():
    assert AiReader("").read("hello") is None


def test_s6_the_other_key_name_is_never_used(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "someone-elses-key")
    assert AiReader("").read("hello") is None
