"""Tests for reading messages with simple rules (SPEC.md, M1, M2, M4 and M8)."""

import pytest

from app.messages import Meaning, read_litres, read_message, read_size
from tests.unclear_messages import UNCLEAR

FOUR_FEET = Meaning("level", feet=4)
BOOKED = Meaning("booked")
ARRIVED = Meaning("arrived", litres=10_000)
TAP = Meaning("tap")
FINISHED = Meaning("finished")


@pytest.mark.parametrize(
    ("text", "meaning"),
    [
        ("sump lo 4 feet neellu unnayi", FOUR_FEET),
        ("tanker book chesanu", BOOKED),
        ("tanker vachindi 10000 litres", ARRIVED),
        ("nalla neellu vachayi", TAP),
        ("neellu ayipoyayi", FINISHED),
    ],
)
def test_m1_the_five_messages(text, meaning):
    assert read_message(text) == meaning


@pytest.mark.parametrize(
    ("text", "meaning"),
    [
        # Telugu script
        ("సంపులో 4 అడుగుల నీళ్లు ఉన్నాయి", FOUR_FEET),
        ("ట్యాంకర్ బుక్ చేశాను", BOOKED),
        ("ట్యాంకర్ వచ్చింది 10000 లీటర్లు", ARRIVED),
        ("నల్లా నీళ్లు వచ్చాయి", TAP),
        ("నీళ్లు అయిపోయాయి", FINISHED),
        # Hindi script
        ("टंकी में 4 फीट पानी है", FOUR_FEET),
        ("टैंकर बुक किया", BOOKED),
        ("टैंकर आ गया 10000 लीटर", ARRIVED),
        ("नल का पानी आया", TAP),
        ("पानी खत्म हो गया", FINISHED),
        # Hindi in English letters
        ("sump mein 4 feet pani hai", FOUR_FEET),
        ("tanker book kar diya", BOOKED),
        ("tanker aa gaya 10,000 litre", ARRIVED),
        ("nal ka pani aa gaya", TAP),
        ("pani khatam ho gaya", FINISHED),
        # English
        ("There is 4 ft of water in the sump.", FOUR_FEET),
        ("Tanker booked!", BOOKED),
        ("Tanker arrived with 10000L", ARRIVED),
        ("Tap water came", TAP),
        ("Water finished", FINISHED),
        # A mix, and digits in other scripts
        ("Water level ippudu ౪ feet undi", FOUR_FEET),
        ("टैंकर vachindi १०००० लीटर", ARRIVED),
    ],
)
def test_m2_telugu_hindi_english_and_a_mix(text, meaning):
    assert read_message(text) == meaning


@pytest.mark.parametrize(
    ("text", "feet"),
    [
        ("4 feet", 4),
        ("4.5 feet", 4.5),
        ("4 feet 6 inches", 4.5),
        ("4ft 6in", 4.5),
        ("4' 6\"", 4.5),
        ("6 inches", 0.5),
        ("0 feet", 0),
        ("-1 feet", -1),
        ("9.75 feet", 9.75),
    ],
)
def test_m4_levels(text, feet):
    assert read_message(text) == Meaning("level", feet=feet)


@pytest.mark.parametrize("text", ["3-4 feet", "4 feet before, 6 feet now", "4 feet 14 inches", "4", "feet"])
def test_m4_unclear_levels_are_not_guessed(text):
    assert read_message(text) is None


@pytest.mark.parametrize(
    ("text", "litres"),
    [
        ("tanker vachindi", None),
        ("tanker vachindi 5000", 5_000),
        ("tanker came, 5,000 litres", 5_000),
        ("tanker came 10k", 10_000),
        ("Tanker came with 5000.", 5_000),
        ("5000 litres water tanker vachindi sir", 5_000),
        ("tanker vachindi 10 thousand", 10_000),
    ],
)
def test_m5_litres_of_a_tanker(text, litres):
    assert read_message(text) == Meaning("arrived", litres=litres)


@pytest.mark.parametrize(("text", "litres"), [("5000", 5_000), ("10,000 litres", 10_000), ("10k", 10_000), ("yes", None), ("4 feet", None)])
def test_m5_a_size_alone(text, litres):
    assert read_litres(text) == litres


@pytest.mark.parametrize(("text", "litres"), [("5", 5_000), ("10", 10_000), ("not 5000", None), ("1000 rupees", None), ("7", None)])
def test_m5_the_answer_to_how_many_litres(text, litres):
    assert read_size(text) == litres


@pytest.mark.parametrize("text", ["yes", "Yes!", "yes sir", "haan ji", "avunu anna", "ok", "OK.", "avunu", "haan", "అవును", "हाँ", "हां"])
def test_m3_words_for_yes(text):
    assert read_message(text) == Meaning("yes")


@pytest.mark.parametrize("text", ["no", "No.", "kaadu", "nahi", "కాదు", "नहीं"])
def test_m3_words_for_no(text):
    assert read_message(text) == Meaning("no")


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "hello",
        "tanker eppudu vastundi",  # when will it come?
        "tanker raledu",  # it did not come
        "tanker nahi aaya",
        "the tanker has not arrived",
        "tanker book cheyyali",  # we must book
        "tanker booking cancelled",
        "water is not finished",
        "neellu ayipotunnayi",  # it is finishing
        "tap water did not come",
        "yes but only half",
        "tanker vachindi 10000 litres, now 6 feet",  # two things at once
        "tanker came and tap water came",
    ],
)
def test_m8_what_the_rules_do_not_understand_is_left_open(text):
    assert read_message(text) is None


@pytest.mark.parametrize("text", UNCLEAR)
def test_m8_a_wrong_understanding_is_worse_than_none(text):
    assert read_message(text) is None


@pytest.mark.parametrize(
    ("kind", "texts"),
    [
        ("level", ["4 ft", "4 feet undi", "ippudu sump lo 4 feet unnayi", "water level 4 feet", "neellu 4.5 feet unnai anna",
                   "sump mein ab 4 feet pani hai", "There is 4 feet water in the sump now", "సంపులో ఇప్పుడు 4 అడుగులు ఉన్నాయి",
                   "टंकी में अभी 4 फीट पानी है", "sump level: 4 feet 6 inches."]),
        ("arrived", ["tanker vachindi", "water tanker vachindi", "tanker vachesindi 10,000 ltrs", "tanker came now", "The tanker has come",
                     "tanker aa gaya hai", "10000 litres tanker vachindi", "ట్యాంకర్ వచ్చేసింది", "टैंकर आ गया है"]),
        ("booked", ["tanker booked", "water tanker booked sir", "tanker book chesam", "tanker book ho gaya", "I booked a tanker",
                    "ట్యాంకర్ బుక్ అయింది", "टैंकर बुक हो गया है"]),
        ("tap", ["nalla vachindi", "nal aa gaya", "municipal water came", "manjeera neellu vachayi", "nalla neellu ippudu vachayi",
                 "నల్లా వచ్చింది", "नल में पानी आया"]),
        ("finished", ["sump lo neellu ayipoyayi", "sump empty", "sump khali hai", "pani khatam", "water is finished", "no water in the sump",
                      "సంపు ఖాళీ", "टंकी खाली है"]),
    ],
)  # fmt: skip
def test_m1_natural_messages_are_understood(kind, texts):
    assert {text: getattr(read_message(text), "kind", None) for text in texts} == dict.fromkeys(texts, kind)
