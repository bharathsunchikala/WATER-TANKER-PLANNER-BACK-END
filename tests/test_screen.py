"""Tests for what the website draws (SPEC.md, D1, D2 and D5)."""

import json

from app.forecast import make_forecast
from app.screen import make_screen
from tests.histories import DEMO_SUMP, SMALL_SUMP, after, booked, level, steady_history, tap


def screen(hours, events, sump=DEMO_SUMP, language="en"):
    return make_screen(make_forecast(events, sump, after(hours)), sump, language)


def demo(feet, *later):
    return steady_history(DEMO_SUMP, DEMO_SUMP.litres(feet), 12_000, delay=30) + list(later)


def test_the_main_line_is_on_the_screen():
    now = screen(0, demo(6))
    assert (now["code"], now["text"]) == ("book_by", "Book by 4:30 AM tomorrow")
    assert now["details"][0].startswith("The water will finish between")


def test_d1_the_sump_is_drawn_at_its_real_level():
    sump = screen(0, demo(6))["sump"]
    assert (sump["full_feet"], sump["feet"], sump["litres"]) == (8, 6, "40,776")
    assert sump["level_known"]


def test_d2_the_two_marks():
    sump = screen(0, demo(6))["sump"]
    assert sump["runs_out_feet"] == 0.8
    assert sump["book_by_feet"] == 3.89  # 26,437 litres


def test_d2_in_a_small_sump_the_book_by_mark_is_at_the_top():
    assert screen(0, steady_history(SMALL_SUMP, 10_000, 5_000), SMALL_SUMP)["sump"]["book_by_feet"] == 6


def test_when_the_level_is_unknown_the_last_one_is_shown_as_old():
    sump = screen(3, demo(6, tap(2)))["sump"]
    assert (sump["feet"], sump["level_known"], sump["book_by_feet"]) == (6, False, None)


def test_without_any_level_the_sump_is_empty():
    sump = screen(0, [], SMALL_SUMP)["sump"]
    assert (sump["feet"], sump["litres"], sump["level_known"]) == (None, None, False)


def test_d5_the_drawing_has_a_text_version():
    assert screen(0, demo(6))["sump"]["description"] == (
        "The sump is 8 feet deep and has 6 feet of water, about 40,776 litres. "
        "Book a tanker when the water is down to 3.9 feet. The pump stops at 0.8 feet."
    )
    assert screen(0, [], SMALL_SUMP)["sump"]["description"] == "The sump is 6 feet deep. The water level is not known."


def test_the_screen_is_plain_data():
    for events in ([], [level(0, 4)], demo(6), demo(6, booked(1)), demo(6, tap(2))):
        for language in ("en", "te", "hi"):
            json.dumps(screen(3, events, language=language))
