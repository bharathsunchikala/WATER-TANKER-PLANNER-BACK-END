"""Tests for the address that Meta calls (SPEC.md, W2, W4, W7 and T5)."""

import json

import pytest
from fastapi.testclient import TestClient

from app import database
from app.api import create_app
from app.messages import Meaning
from app.settings import Settings
from tests.database_help import URL, add_building, needs_database
from tests.histories import after
from tests.test_whatsapp import SECRET, delivery, signed, text_message

SETTINGS = Settings(database_url=URL or "", whatsapp_app_secret=SECRET, whatsapp_verify_token="hello-meta", owner_email="owner@example.com")


class PretendWhatsApp:
    works = True

    def __init__(self):
        self.sent = []

    def send(self, user_id, lines):
        self.sent.append((user_id, lines))
        return self.works


class PretendMail:
    works = True

    def __init__(self):
        self.sent = []

    def send(self, to, subject, lines):
        self.sent.append((to, subject, lines))
        return self.works


@pytest.fixture
def whatsapp():
    return PretendWhatsApp()


@pytest.fixture
def mail():
    return PretendMail()


def make_web(whatsapp, mail, ask_ai=None, settings=SETTINGS):
    return TestClient(create_app(settings, clock=lambda: after(0), ask_ai=ask_ai, whatsapp=whatsapp, mail=mail))


def post(web, *messages, signature=None):
    body = json.dumps(delivery(*messages)).encode()
    return web.post("/api/whatsapp", content=body, headers={"X-Hub-Signature-256": signature or signed(body)})


# Meta checks the address once


def test_meta_can_check_the_address():
    web = TestClient(create_app(Settings(whatsapp_verify_token="hello-meta")))
    right = {"hub.mode": "subscribe", "hub.verify_token": "hello-meta", "hub.challenge": "12345"}
    answer = web.get("/api/whatsapp", params=right)
    assert (answer.status_code, answer.text) == (200, "12345")
    assert web.get("/api/whatsapp", params=right | {"hub.verify_token": "wrong"}).status_code == 403


def test_without_settings_the_address_is_closed():
    web = TestClient(create_app(Settings()))
    assert web.get("/api/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "", "hub.challenge": "1"}).status_code == 403
    assert post(web, text_message()).status_code == 403


def test_w2_a_wrong_signature_is_refused(whatsapp, mail):
    web = make_web(whatsapp, mail, settings=Settings(whatsapp_app_secret=SECRET))
    assert post(web, text_message(), signature="sha256=00").status_code == 403
    assert whatsapp.sent == []


# With a database


@pytest.fixture
def ravi(db):
    building = add_building(db)
    person = database.add_person(db, building.id, "Ravi", "watchman", "en")
    database.join(db, person.join_code, "IN.1")
    db.commit()
    return building


@needs_database
def test_a_message_gets_a_reply(db, ravi, whatsapp, mail):
    assert post(make_web(whatsapp, mail), text_message()).status_code == 200
    assert whatsapp.sent == [("IN.1", ["4 feet of water in the sump. Is that right?"])]


@needs_database
def test_w4_the_same_delivery_twice_gets_one_reply(db, ravi, whatsapp, mail):
    web = make_web(whatsapp, mail)
    post(web, text_message())
    assert post(web, text_message()).status_code == 200
    assert len(whatsapp.sent) == 1


@needs_database
def test_w2_strangers_get_no_reply(db, ravi, whatsapp, mail):
    assert post(make_web(whatsapp, mail), text_message(from_user_id="IN.666")).status_code == 200
    assert whatsapp.sent == []


@needs_database
def test_w7_the_owner_gets_one_email_a_day_when_whatsapp_stops_working(db, ravi, whatsapp, mail):
    whatsapp.works = False
    web = make_web(whatsapp, mail)
    post(web, text_message())
    post(web, text_message(id="wamid.2"))
    assert [(to, subject) for to, subject, _ in mail.sent] == [("owner@example.com", "WhatsApp stopped working")]


@needs_database
def test_w7_the_owner_is_told_later_when_the_email_did_not_work(db, ravi, whatsapp, mail):
    whatsapp.works = mail.works = False
    web = make_web(whatsapp, mail)
    post(web, text_message())
    mail.works = True
    post(web, text_message(id="wamid.2"))
    post(web, text_message(id="wamid.3"))
    assert len(mail.sent) == 2  # one that failed, one that worked, and then no more


@needs_database
def test_t5_whatsapp_has_its_own_limit_of_50_ai_reads(db, ravi, whatsapp, mail):
    asked = []

    def ai(text):
        asked.append(text)
        return Meaning("booked")

    web = make_web(whatsapp, mail, ask_ai=ai)
    for number in range(52):
        post(web, text_message(id=f"wamid.{number}", text={"body": f"strange {number}"}))
    assert len(asked) == 50


@needs_database
@pytest.mark.parametrize("language,transcript", [("te", "సంపులో 4 అడుగుల నీళ్లు ఉన్నాయి."), ("hi", "टंकी में 4 फीट पानी है।")])
def test_m10_voice_report_requires_a_typed_confirmation(db, ravi, whatsapp, mail, language, transcript):
    calls = []
    db.execute("UPDATE people SET language = %s", (language,))
    db.commit()

    def read(media_id, lang):
        calls.append((media_id, lang))
        return transcript

    web = TestClient(create_app(SETTINGS, whatsapp=whatsapp, mail=mail, read_voice=read))
    note = text_message(type="audio", audio={"id": "777", "voice": True})
    post(web, note, note, note | {"from_user_id": "IN.unknown", "id": "other"})
    assert calls == [("777", language)]
    assert database.load_events(db, ravi.id) == []
    assert "4" in whatsapp.sent[0][1][0]
    post(web, text_message(id="yes", text={"body": "yes"}))
    assert [e.feet for e in database.load_events(db, ravi.id)] == [4]


@needs_database
@pytest.mark.parametrize("result", ["yes", "delete my data", "private information", None])
def test_m10_voice_cannot_confirm_or_delete(db, ravi, whatsapp, result):
    web = TestClient(create_app(SETTINGS, whatsapp=whatsapp, read_voice=lambda *args: result))
    post(web, text_message(), text_message(id="note", type="audio", audio={"id": "777", "voice": True}))
    assert database.load_events(db, ravi.id) == []
    assert database.find_person(db, "IN.1").waiting.feet == 4
    assert "type" in whatsapp.sent[-1][1][0].lower()


@needs_database
def test_m10_repeated_notes_are_limited_before_downloading(db, ravi, whatsapp):
    calls = []
    web = TestClient(create_app(SETTINGS, whatsapp=whatsapp, read_voice=lambda media, lang: calls.append(media)))
    notes = [text_message(id=f"note-{i}", type="audio", audio={"id": str(i), "voice": True}) for i in range(11)]
    assert post(web, *notes).status_code == 200
    assert calls == [str(i) for i in range(10)]
    assert "type" in whatsapp.sent[-1][1][0].lower()
