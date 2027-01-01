"""The conversation with the watchman (SPEC.md, M3 to M9).

One function answers one message. The "try it" box and WhatsApp both use it. It saves
nothing itself: it says what to save, and what now waits for a "yes".
"""

from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

from app.forecast import ROUNDING, Event, find_gaps, in_time_order, make_forecast, to_reading
from app.main_line import main_line
from app.messages import (
    is_denial,
    is_private,
    is_tanker_size,
    read_bare_number,
    read_litres,
    read_message,
    read_size,
    without_no,
)
from app.texts import EXAMPLES, say, say_decimal, say_number

WAITS_FOR = timedelta(hours=12)  # M3


@dataclass(frozen=True)
class Waiting:
    """M3: the one message that is not saved yet."""

    kind: str  # "level", "finished", "booked", "arrived" or "tap"
    time: datetime  # when it was sent, which is also the time that is saved
    feet: float | None = None
    litres: float | None = None
    question: str = "confirm"  # what we asked: "confirm", "litres" (M5), "tap" (M7) or "level" (M4, M5)
    private: bool = False  # C4


@dataclass(frozen=True)
class Answer:
    lines: list[str]
    waiting: Waiting | None = None
    saved: list[Event] = field(default_factory=list)
    choices: list[str] = field(default_factory=list)  # buttons for the next message
    understood: bool = True


def reply_to(text, sent, waiting, events, sump, language, ask_ai):
    """Answer one message. `ask_ai` is a function that is used only when the simple rules fail (M8)."""
    if waiting and sent - waiting.time > WAITS_FOR:
        waiting = None
    if waiting and sent < waiting.time:  # an older message that arrived late
        return ask_again(waiting, language)
    understood = waiting and read_answer(text, sent, waiting)
    if not understood:
        meaning = read_message(text) or ask_ai(text)
        if not meaning:
            return not_understood(text, waiting, language)
        if meaning.kind == "yes" or (meaning.kind == "tap" and waiting and waiting.question == "tap"):
            return answer_to_yes(waiting, events, sump, sent, language)
        if meaning.kind == "no":
            dropped = waiting and waiting.question in ("confirm", "litres")
            return Answer([say(language, "not_saved" if dropped else "ok")])
        private = meaning.kind == "arrived" and is_private(text)
        understood = Waiting(meaning.kind, sent, meaning.feet, meaning.litres, private=private)
        if meaning.kind == "arrived" and waiting and waiting.question == "tap":
            understood = replace(understood, time=waiting.time)  # M7: this tanker explains the higher level

    if understood.kind == "level" and not 0 <= understood.feet <= sump.full_depth_ft:
        asked = Waiting("level", sent, question="level")
        return Answer([say(language, "level_impossible", full=say_decimal(sump.full_depth_ft))], asked)
    if understood.kind == "arrived" and not is_tanker_size(understood.litres or 0):
        return ask_again(replace(understood, litres=None, question="litres"), language)
    return confirm(understood, language)


def read_answer(text, sent, waiting):
    """A short answer to our own question, or a correction like "no, 5 feet". None for anything else."""
    if waiting.question == "litres":
        litres = read_size(text)
        private = waiting.private or is_private(text)
        return litres and replace(waiting, litres=litres, private=private, question="confirm")
    if waiting.question == "level":
        feet = read_bare_number(text)
        return None if feet is None else Waiting("level", sent, feet=feet)
    correction = without_no(text)
    if waiting.question == "confirm" and correction:
        meaning = read_message(correction)
        if waiting.kind == "level" and meaning and meaning.kind == "level":
            return Waiting("level", sent, feet=meaning.feet)
        litres = read_litres(correction)
        if waiting.kind == "arrived" and litres:
            return replace(waiting, litres=litres, private=waiting.private or is_private(correction))
    return None


def not_understood(text, waiting, language):
    """M9: show the examples. What still waits is said again, so everyone knows what "yes" would save."""
    lines = [say(language, "not_understood"), *EXAMPLES[language]]
    if waiting and is_denial(text):
        return Answer([say(language, "not_saved"), *lines], understood=False)
    if waiting:
        again = ask_again(waiting, language)
        return Answer([*lines, *again.lines], waiting, choices=again.choices, understood=False)
    return Answer(lines, understood=False)


def ask_again(waiting, language):
    """Say the question that is still open."""
    questions = {"litres": "how_many_litres", "level": "how_many_feet", "tap": "did_tap_come"}
    if waiting.question == "confirm":
        return confirm(waiting, language)
    return Answer([say(language, questions[waiting.question])], waiting, choices=choices_for(waiting, language))


def confirm(waiting, language):
    """M3: say what was understood, and wait for "yes"."""
    values = {}
    if waiting.kind == "level":
        values["feet"] = say_decimal(waiting.feet)
    if waiting.kind == "arrived":
        values["litres"] = say_number(waiting.litres)
    key = "heard_private" if waiting.private else f"heard_{waiting.kind}"
    line = f"{say(language, key, **values)} {say(language, 'right')}"
    return Answer([line], waiting, choices=choices_for(waiting, language))


def choices_for(waiting, language):
    if waiting.question == "level":
        return []
    if waiting.question == "litres":
        return [say(language, "litres", litres=litres) for litres in ("5,000", "10,000")]
    return [say(language, "yes"), say(language, "no")]


def answer_to_yes(waiting, events, sump, now, language):
    if not waiting:
        return Answer([say(language, "nothing_waiting")])
    if waiting.question in ("litres", "level"):
        return ask_again(waiting, language)

    event = Event(waiting.kind, waiting.time, waiting.feet, waiting.litres, waiting.private)
    saved = say(language, "saved")
    if waiting.kind == "level" and rose_for_no_known_reason(event, events, sump):
        question = Waiting("tap", waiting.time, question="tap")
        choices = choices_for(question, language)
        return Answer([saved, say(language, "did_tap_come")], question, [event], choices)
    if waiting.kind == "arrived" and not tanker_fits(event, events, sump):
        return Answer([saved, say(language, "level_after_tanker")], Waiting("level", now, question="level"), [event])
    if waiting.kind == "tap" and waiting.question != "tap":
        return Answer([saved, say(language, "level_after_tap")], Waiting("level", now, question="level"), [event])
    line = main_line(make_forecast([*events, event], sump, now), language)
    return Answer([saved, line.text], saved=[event])


def rose_for_no_known_reason(level, events, sump):
    """M7: more water than at the last reading, and nobody reported where it came from."""
    earlier = [event for event in events if event.time <= level.time]
    gaps = find_gaps(in_time_order([*earlier, level]), sump)
    if not gaps:
        return False
    gap = gaps[-1]
    return gap.end.litres - gap.start.litres > ROUNDING and not gap.tankers and not gap.tap_came


def tanker_fits(tanker, events, sump):
    """M5: was there room for it, as far as we know? A reading at the same time already includes it."""
    if any(event.time == tanker.time and to_reading(event, sump) for event in events):
        return True
    before = make_forecast(events, sump, tanker.time)
    return before.litres is None or before.litres + tanker.litres <= sump.full_litres + ROUNDING
