"""Tests for WhatsApp messages from start to end, with a real database (SPEC.md, section 11, S3, S4 and A2)."""

from datetime import timedelta

import pytest

from app import database
from app.accuracy import SavedForecast
from app.forecast import Event
from app.messages import Meaning
from app.watchman import answer_message
from app.whatsapp import Message
from tests.database_help import add_building, needs_database
from tests.histories import SMALL_SUMP, after, steady_history

pytestmark = needs_database


class Phone:
    """Someone with WhatsApp."""

    def __init__(self, db, user_id="IN.1"):
        self.db, self.user_id, self.now, self.count = db, user_id, after(0), 0

    def send(self, text, ai=lambda text: None, wait=timedelta(minutes=1), id=None):
        self.now += wait
        self.count += 1
        message = Message(id or f"{self.user_id}-{self.count}", self.user_id, self.now, text)
        return answer_message(self.db, message, ai)


@pytest.fixture
def building(db):
    return add_building(db)


@pytest.fixture
def watchman(db, building):
    phone = Phone(db)
    phone.send(f"join {database.add_person(db, building.id, 'Ravi', 'watchman', 'en').join_code}")
    return phone


# W2 and W3: who may write


def test_w2_strangers_are_ignored(db, building):
    assert Phone(db, "IN.99").send("4 feet") is None
    assert db.execute("SELECT count(*) FROM seen_messages").fetchone() == (0,)


def test_w3_a_person_joins_with_a_code_once(db, building):
    code = database.add_person(db, building.id, "Ravi", "watchman", "te").join_code
    ravi, thief = Phone(db, "IN.1"), Phone(db, "IN.2")
    assert ravi.send(f" JOIN {code.upper()} ") == ["మీరు ఇప్పుడు జాబితాలో ఉన్నారు. మొదటి నీటి మట్టం పంపండి, ఉదాహరణకు: 4 అడుగులు"]
    assert thief.send(f"join {code}") is None
    assert ravi.send("4 feet") is not None


def test_w3_a_wrong_code_gets_no_answer(db, building):
    database.add_person(db, building.id, "Ravi", "watchman", "en")
    assert Phone(db).send("join 00000000") is None
    assert Phone(db).send("join") is None


def test_w3_join_codes_are_hard_to_guess(db, building):
    codes = {database.add_person(db, building.id, "Ravi", "watchman", "en").join_code for _ in range(20)}
    assert len(codes) == 20 and all(len(code) == 10 for code in codes)


# The conversation


def test_a_message_and_yes_save_an_event(db, building, watchman):
    assert watchman.send("sump lo 4 feet neellu unnayi") == ["4 feet of water in the sump. Is that right?"]
    sent = watchman.now
    assert database.load_events(db, building.id) == []
    assert watchman.send("avunu")[0] == "Saved."
    assert database.load_events(db, building.id) == [Event("level", sent, feet=4)]


def test_two_people_do_not_answer_for_each_other(db, building, watchman):
    other = Phone(db, "IN.2")
    other.send(f"join {database.add_person(db, building.id, 'Sita', 'committee', 'en').join_code}")
    watchman.send("4 feet")
    assert other.send("yes") == ["There is nothing to save right now."]
    assert watchman.send("yes")[0] == "Saved."


def test_a_picture_gets_the_examples(db, watchman):
    assert watchman.send(None)[0].startswith("Sorry, I did not understand.")


def test_m8_the_ai_helps_here_too(db, building, watchman):
    assert watchman.send("naalugu", ai=lambda text: Meaning("level", feet=4)) == ["4 feet of water in the sump. Is that right?"]


# W4: messages that arrive twice


def test_w4_the_message_id_is_not_stored_as_it_is(db, building, watchman):
    # Meta writes the phone number into the ID, in base64
    watchman.send("4 feet", id="wamid.HBgLMTY0NjcwNDM1OTUVAgASGBQz")
    rows = str(db.execute("SELECT * FROM seen_messages").fetchall())
    assert "HBgLMTY0NjcwNDM1OTUV" not in rows and "wamid" not in rows


def test_w4_a_message_that_arrives_twice_is_counted_once(db, building, watchman):
    watchman.send("4 feet")
    assert watchman.send("yes", id="same") is not None
    assert watchman.send("yes", id="same") is None
    watchman.send("tanker vachindi 5000", id="again")
    assert watchman.send("tanker vachindi 5000", id="again") is None
    assert len(database.load_events(db, building.id)) == 1


# S3 and S4


def test_s3_the_text_of_messages_is_not_stored(db, building, watchman):
    watchman.send("4 feet and a secret")
    everything = ""
    for (table,) in db.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'").fetchall():
        everything += str(db.execute(f"SELECT * FROM {table}").fetchall())
    assert "secret" not in everything


@pytest.mark.parametrize("text", ["delete my data", "Delete my data.", "నా డేటా తొలగించండి", "मेरा डेटा हटाओ"])
def test_s4_delete_my_data(db, building, watchman, text):
    watchman.send("4 feet")
    watchman.send("yes")
    watchman.send("5 feet")
    assert watchman.send(text) == ["Your name and your WhatsApp ID are deleted. The water levels stay, because they are about the building."]
    assert database.load_people(db, building.id) == []
    assert len(database.load_events(db, building.id)) == 1
    assert watchman.send("4 feet") is None


@pytest.mark.parametrize("text", ["Please don't delete my data", "how do I delete my data?", "delete my data not now"])
def test_s4_only_a_clear_request_deletes(db, building, watchman, text):
    watchman.send(text)
    assert len(database.load_people(db, building.id)) == 1


def test_s4_a_polite_request_works(db, building, watchman):
    watchman.send("please delete my data sir")
    assert database.load_people(db, building.id) == []


# A2: each real reading saves its forecast


def test_a2_a_reading_saves_a_forecast_and_other_messages_do_not(db, building, watchman):
    database.save_events(db, building.id, steady_history(SMALL_SUMP, 8_000, 2_000))
    watchman.send("tanker book chesanu")
    watchman.send("yes")
    assert database.load_forecasts(db, building.id) == []
    watchman.send("4.5 feet")
    sent = watchman.now
    watchman.send("yes")
    [forecast] = database.load_forecasts(db, building.id)
    assert forecast == SavedForecast(sent, pytest.approx(7_500), pytest.approx(2_000), pytest.approx(2_000))
