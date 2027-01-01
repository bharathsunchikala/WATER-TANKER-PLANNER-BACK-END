"""Answers one WhatsApp message with the database (SPEC.md, section 11).

Everything here happens in one transaction: all of it is saved, or nothing.
"""

from app import database
from app.accuracy import forecast_to_save
from app.conversation import WAITS_FOR, Answer, ask_again, reply_to
from app.forecast import to_reading
from app.messages import POLITE, take_out, words_only
from app.texts import say

DELETE_WORDS = [
    "delete my data",
    "నా డేటా తొలగించండి",
    "నా డేటా తొలగించు",
    "मेरा डेटा हटाओ",
    "मेरा डेटा हटाएं",
    "मेरा डेटा हटा दो",
]


def answer_message(db, message, ask_ai, read_voice=None):
    """The lines to send back, or None when there is nothing to say."""
    person = database.find_person(db, message.user_id)
    if not person:
        return answer_stranger(db, message)
    if not database.is_new_message(db, message.id):
        return None
    if wants_to_be_deleted(message.text or ""):
        database.delete_person(db, person.building_id, person.id)
        return [say(person.language, "data_deleted")]

    building = database.get_building(db, person.building_id)
    events = database.load_events(db, building.id)
    text, sent = message.text or "", message.time
    if message.voice_id:
        answer = voice_proposal(message, person, building.sump, read_voice)
    else:
        answer = reply_to(text, sent, person.waiting, events, building.sump, person.language, ask_ai)
    save_answer(db, building, events, answer)
    database.update_person(db, person.id, answer.waiting, max(sent, person.last_message_at or sent))
    return answer.lines


def voice_proposal(message, person, sump, read_voice):
    """M10: treat speech as a fresh report. Only typed replies can act on pending data."""
    language, waiting = person.language, person.waiting
    if waiting and message.time < waiting.time:
        return ask_again(waiting, language)
    if waiting and message.time - waiting.time > WAITS_FOR:
        waiting = None
    text = read_voice(message.voice_id, language) if read_voice else None
    if text:
        proposal = reply_to(text, message.time, None, [], sump, language, lambda _: None)
        if proposal.waiting and not proposal.saved:
            return Answer([*proposal.lines, say(language, "voice_confirm")], proposal.waiting)
    lines = [say(language, "voice_retry")]
    if waiting:
        lines.extend(ask_again(waiting, language).lines)
    return Answer(lines, waiting)


def wants_to_be_deleted(text):
    """S4: only when the message says nothing else, so "don't delete my data" is safe."""
    _, words = take_out(words_only(text), POLITE)
    return words in map(words_only, DELETE_WORDS)


def answer_stranger(db, message):
    """W2 and W3: only a join code gets an answer."""
    words = words_only(message.text or "").split()
    if len(words) != 2 or words[0] != "join":
        return None
    person = database.join(db, words[1], message.user_id)
    if not person:
        return None
    database.is_new_message(db, message.id)
    database.update_person(db, person.id, None, message.time)
    return [say(person.language, "joined")]


def save_answer(db, building, events, answer):
    """Save the confirmed events, and the forecast at each new reading (A2)."""
    database.save_events(db, building.id, answer.saved)
    for event in answer.saved:
        if to_reading(event, building.sump):
            forecast = forecast_to_save([*events, *answer.saved], building.sump, event.time)
            if forecast:
                database.save_forecast(db, building.id, forecast)
