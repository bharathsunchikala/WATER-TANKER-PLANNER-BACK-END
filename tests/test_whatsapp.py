"""Tests for the WhatsApp connection (SPEC.md, W1 to W3, W5 and S3). Nothing leaves this computer."""

import hashlib
import hmac
import json
from datetime import datetime, timezone

import httpx
import pytest

from app.whatsapp import WhatsApp, read_messages, signature_is_right

SECRET = "app-secret"


def signed(body, secret=SECRET):
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def delivery(*messages):
    """What Meta sends, as in its documents."""
    value = {"messaging_product": "whatsapp", "contacts": [{"profile": {"name": "Ravi"}, "user_id": "IN.1"}], "messages": list(messages)}
    return {"object": "whatsapp_business_account", "entry": [{"id": "1", "changes": [{"value": value, "field": "messages"}]}]}


def text_message(**changes):
    return {"from_user_id": "IN.1", "id": "wamid.1", "timestamp": "1797226200", "type": "text", "text": {"body": "4 feet"}} | changes


# W2: the signature


def test_w2_a_message_from_meta_has_the_right_signature():
    assert signature_is_right(b'{"a": 1}', signed(b'{"a": 1}'), SECRET)


@pytest.mark.parametrize("header", [None, "", "sha256=", "sha256=00", "sha1=abc", signed(b"other"), signed(b'{"a": 1}', "other-secret"), "sha256=é"])
def test_w2_anything_else_is_refused(header):
    assert not signature_is_right(b'{"a": 1}', header, SECRET)


def test_w2_without_a_secret_nothing_is_accepted():
    assert not signature_is_right(b"{}", signed(b"{}", ""), "")


# W3: who sent it


def test_w3_people_are_recognised_by_metas_user_id():
    [message] = read_messages(delivery(text_message()))
    assert (message.id, message.user_id, message.text) == ("wamid.1", "IN.1", "4 feet")
    assert message.time == datetime.fromtimestamp(1797226200, timezone.utc)


def test_w3_the_phone_number_is_never_kept():
    [message] = read_messages(delivery(text_message(**{"from": "919999900000"})))
    assert "919999900000" not in repr(message)


def test_a_picture_or_voice_note_has_no_text():
    [message] = read_messages(delivery(text_message(type="image", image={"id": "5"})))
    assert message.text is None


def test_reports_about_our_own_messages_are_skipped():
    report = {"object": "whatsapp_business_account", "entry": [{"changes": [{"field": "messages", "value": {"statuses": [{"id": "wamid.9", "status": "read"}]}}]}]}
    assert read_messages(report) == []


@pytest.mark.parametrize("strange", [{}, [], None, {"entry": None}, {"entry": [{"changes": [{"value": {"messages": [{}]}}]}]}, delivery(text_message(timestamp="soon")), delivery(text_message(text="4 feet"))])
def test_strange_deliveries_do_not_crash(strange):
    assert read_messages(strange) == []


def test_w4_one_unreadable_message_does_not_lose_the_others():
    strange = {"id": "wamid.0", "timestamp": "1797226200", "type": "system"}
    [message] = read_messages(delivery(strange, text_message()))
    assert message.text == "4 feet"
    two_parts = {"entry": [{"changes": None}, *delivery(text_message())["entry"]]}
    assert len(read_messages(two_parts)) == 1


# Sending


def whatsapp(answer, seen=None):
    def reply(request):
        if seen is not None:
            seen.append(request)
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(answer, json={})

    return WhatsApp("token-123", "555", httpx.Client(transport=httpx.MockTransport(reply)))


def test_w3_the_reply_goes_to_the_user_id():
    seen = []
    assert whatsapp(200, seen).send("IN.1", ["Saved.", "Book now"])
    [request] = seen
    assert str(request.url) == "https://graph.facebook.com/v26.0/555/messages"
    assert request.headers["authorization"] == "Bearer token-123"
    assert json.loads(request.content) == {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "recipient": "IN.1",
        "type": "text",
        "text": {"body": "Saved.\nBook now"},
    }


@pytest.mark.parametrize("answer", [401, 500, httpx.ConnectError("no internet"), httpx.ReadTimeout("slow")])
def test_w7_a_failed_reply_is_noticed_and_does_not_crash(answer):
    assert not whatsapp(answer).send("IN.1", ["Saved."])


def test_s3_failures_are_logged_without_text_or_names(caplog):
    whatsapp(401).send("IN.1", ["secret text"])
    assert "401" in caplog.text
    assert "secret text" not in caplog.text and "IN.1" not in caplog.text and "token-123" not in caplog.text
