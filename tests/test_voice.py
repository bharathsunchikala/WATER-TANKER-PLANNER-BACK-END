"""M10. No actual audio, tokens or external requests are used."""

import httpx
import pytest

from app.voice import VoiceReader
from app.whatsapp import WhatsApp, read_messages
from tests.test_whatsapp import delivery, text_message

MEDIA = "https://lookaside.fbsbx.com/whatsapp_business/attachments/?id=1"
AUDIO = b"OggS" + bytes(30) + b"OpusHead"


def note(**fields):
    return text_message(type="audio", audio={"id": "123", "voice": True} | fields)


def test_m10_only_voice_notes_are_downloaded():
    voice, music = read_messages(delivery(note(), note(voice=False)))
    assert voice.voice_id == "123" and voice.text is None
    assert music.voice_id is None


def reader(handler, key="speech"):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return VoiceReader(key, WhatsApp("meta", "555", client), client)


@pytest.mark.parametrize("language,code", [("te", "te-IN"), ("hi", "hi-IN"), ("en", "en-IN")])
def test_m10_speech_service_gets_only_audio_and_language_settings(language, code):
    def handle(request):
        if request.url.host == "api.sarvam.ai":
            assert request.headers["api-subscription-key"] == "speech"
            assert "authorization" not in request.headers
            assert code.encode() in request.content and AUDIO in request.content
            assert b"IN.1" not in request.content
            return httpx.Response(200, json={"transcript": " 4 feet "})
        assert request.headers["authorization"] == "Bearer meta"
        assert "api-subscription-key" not in request.headers
        if str(request.url) == MEDIA:
            return httpx.Response(200, content=AUDIO)
        assert request.url.path.endswith("/123") and request.url.params["phone_number_id"] == "555"
        return httpx.Response(200, json={"url": MEDIA, "mime_type": "audio/ogg; codecs=opus"})

    assert reader(handle).read("123", language) == "4 feet"


@pytest.mark.parametrize("metadata", [
    {"url": "https://example.org/"}, {"url": "http://lookaside.fbsbx.com/"},
    {"url": MEDIA, "file_size": 9999999}, {"url": MEDIA, "mime_type": "image/png"}, {}, [],
])
def test_m10_untrusted_or_oversized_media_is_not_downloaded(metadata):
    def handle(request):
        assert request.url.host == "graph.facebook.com"
        return httpx.Response(200, json=metadata)

    assert reader(handle).read("123", "hi") is None


def test_m10_disabled_or_invalid_media_makes_no_calls():
    def unexpected(request):
        pytest.fail("unexpected network request")

    assert reader(unexpected, "").read("123", "hi") is None
    assert reader(unexpected).read("../messages", "hi") is None


@pytest.mark.parametrize("audio", [b"not audio", AUDIO + bytes(524288)])
def test_m10_actual_stream_must_also_pass_checks(audio):
    def handle(request):
        if request.url.host == "graph.facebook.com":
            return httpx.Response(200, json={"url": MEDIA})
        assert str(request.url) == MEDIA
        return httpx.Response(200, content=audio)

    assert reader(handle).read("123", "hi") is None


@pytest.mark.parametrize("response", [None, " ", "x" * 201, [], 1])
def test_m10_bad_speech_results_or_network_errors_fall_back_to_text(response):
    def handle(request):
        if request.url.host == "graph.facebook.com":
            return httpx.Response(200, json={"url": MEDIA})
        if str(request.url) == MEDIA:
            return httpx.Response(200, content=AUDIO)
        if response is None:
            raise httpx.ReadTimeout("offline")
        return httpx.Response(200, json={"transcript": response})

    assert reader(handle).read("123", "hi") is None
