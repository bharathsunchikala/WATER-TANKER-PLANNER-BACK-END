"""Turns a forecast into plain data that the website can draw (SPEC.md, D1 and D2)."""

from app.main_line import main_line
from app.texts import say, say_decimal, say_number


def make_screen(forecast, sump, language):
    line = main_line(forecast, language)
    return {
        "code": line.code,
        "text": line.text,
        "details": line.details,
        "sump": draw_sump(forecast, sump, language),
    }


def draw_sump(forecast, sump, language):
    """The drawing: how high the water is, and the two marks. A value is None when we can't know it."""
    level_known = forecast.litres is not None
    litres = forecast.litres
    if not level_known and forecast.last_reading:
        litres = forecast.last_reading.litres  # shown as an old level
    run_out = forecast.run_out
    drawing = {
        "full_feet": sump.full_depth_ft,
        "feet": None if litres is None else round(sump.feet(litres), 2),
        "litres": None if litres is None else say_number(litres),
        "level_known": level_known,
        "runs_out_feet": round(sump.feet(sump.pump_limit_litres), 2),
        "book_by_feet": round(sump.feet(run_out.book_by_litres), 2) if run_out else None,
    }
    return drawing | {"description": describe(drawing, language)}


def describe(drawing, language):
    """D5: the drawing in words, for screen readers."""
    full = say_decimal(drawing["full_feet"])
    if not drawing["level_known"]:
        return say(language, "sump_unknown", full=full)
    sentences = [say(language, "sump_level", full=full, feet=say_decimal(drawing["feet"], 1), litres=drawing["litres"])]
    if drawing["book_by_feet"] is not None:
        sentences.append(say(language, "sump_book_by", feet=say_decimal(drawing["book_by_feet"], 1)))
    sentences.append(say(language, "sump_pump_stops", feet=say_decimal(drawing["runs_out_feet"], 1)))
    return " ".join(sentences)
