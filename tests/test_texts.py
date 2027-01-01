"""Tests for how times and numbers look (SPEC.md, D5 and F11)."""

import re
from datetime import timezone

from app.messages import read_litres, read_message
from app.texts import EXAMPLES, LANGUAGES, TEXTS, say, say_decimal, say_number, say_range, say_time
from tests.histories import after


def test_d5_numbers_in_indian_style():
    numbers = [0, 950, 1_000, 54_368, 100_000, 339_508, 12_345_678]
    assert [say_number(n) for n in numbers] == ["0", "950", "1,000", "54,368", "1,00,000", "3,39,508", "1,23,45,678"]


def test_d5_litres_are_rounded_to_whole_numbers():
    assert say_number(11_326.72) == "11,327"


def test_d5_twelve_hour_times():
    noon, midnight, half_past_twelve, evening = after(12), after(0), after(12.5), after(18)
    now = after(1)
    assert say_time("en", noon, now) == "12:00 PM today"
    assert say_time("en", midnight, now) == "12:00 AM today"
    assert say_time("en", half_past_twelve, now) == "12:30 PM today"
    assert say_time("en", evening, now) == "6:00 PM today"


def test_nearby_days_have_names_and_others_have_a_date():
    now = after(20)
    assert say_time("en", after(-1), now) == "11:00 PM yesterday"
    assert say_time("en", after(24), now) == "12:00 AM tomorrow"
    assert say_time("en", after(48 + 9), now) == "9:00 AM on Wednesday, 16 December"


def test_times_are_always_in_india_time():
    # 6:30 PM in London is midnight in India
    assert say_time("en", after(24).astimezone(timezone.utc), after(20)) == "12:00 AM tomorrow"


def test_a_range_on_one_day_names_the_day_once():
    assert say_range("en", after(14), after(18.5), after(1)) == "between 2:00 PM and 6:30 PM today"
    assert say_range("en", after(14), after(25), after(1)) == "between 2:00 PM today and 1:00 AM tomorrow"


def test_decimals_have_no_useless_zeros():
    assert [say_decimal(n) for n in (4, 4.5, 4.4166, 10, 0)] == ["4", "4.5", "4.42", "10", "0"]


# D4: English, Telugu and Hindi


def test_d4_every_text_exists_in_3_languages_with_the_same_gaps():
    for key, versions in TEXTS.items():
        assert tuple(versions) == LANGUAGES, key
        gaps = [set(re.findall(r"{(\w+)}", version)) for version in versions.values()]
        assert gaps[0] == gaps[1] == gaps[2], key


def test_d4_times_in_telugu_and_hindi():
    now = after(20)
    assert say_time("te", after(24 + 18), now) == "రేపు 6:00 PM"
    assert say_time("hi", after(24 + 18), now) == "कल 6:00 PM"
    assert say_time("hi", after(-1), now) == "बीते कल 11:00 PM"
    assert say_time("te", after(48 + 9), now) == "బుధవారం, 16 డిసెంబర్ 9:00 AM"
    assert say_range("hi", after(24 + 14), after(24 + 18), now) == "कल 2:00 PM और 6:00 PM के बीच"


def test_m9_the_rules_understand_every_example():
    kinds = ["level", "booked", "arrived", "tap", "finished"]
    for language in LANGUAGES:
        assert [read_message(example).kind for example in EXAMPLES[language]] == kinds, language


def test_t3_the_rules_understand_every_button():
    for language in LANGUAGES:
        assert read_message(say(language, "yes")).kind == "yes"
        assert read_message(say(language, "no")).kind == "no"
        assert read_litres(say(language, "litres", litres="10,000")) == 10_000
