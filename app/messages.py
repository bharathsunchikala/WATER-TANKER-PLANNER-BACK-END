"""Reads one message with simple rules (SPEC.md, M1, M2, M4 and M8).

The rules never guess. They understand a message only when they know every single word in it.
One unknown word can turn the meaning around: "tanker nai aaya" means that it did not come.
Then the answer is None, and the AI or the watchman must help.
"""

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Meaning:
    kind: str  # "level", "finished", "booked", "arrived", "tap", "yes" or "no"
    feet: float | None = None  # only for "level"
    litres: float | None = None  # only for "arrived", None when the message does not say


YES = ["yes", "y", "ok", "okay", "correct", "avunu", "sare", "haan", "han", "ha", "అవును", "సరే", "हाँ", "हां", "ठीक है"]
NO = ["no", "n", "wrong", "kaadu", "kadu", "nahi", "nahin", "కాదు", "नहीं", "नही"]
POLITE = ["sir", "madam", "anna", "garu", "bhai", "ji", "please", "సార్", "అన్నా", "గారు", "सर", "भैया", "जी"]

# What a message can be about
TANKER = ["tanker", "tankar", "ట్యాంకర్", "టాంకర్", "టాంకరు", "ట్యాంకరు", "टैंकर", "टेंकर"]
TAP = [
    "tap", "nalla", "nala", "nal", "municipal", "manjeera", "manjira",
    "నల్లా", "నల్ల", "కుళాయి", "మంజీరా", "नल", "नल्ला",
]  # fmt: skip
CAME = [
    "came", "has come", "have come", "has arrived", "arrived", "delivered",
    "vachindi", "vacchindi", "vachesindi", "vachayi", "vacchayi", "aaya", "aya", "aa gaya", "aagaya", "aa gayi",
    "వచ్చింది", "వచ్చేసింది", "వచ్చాయి", "వచ్చాయ్", "आया", "आ गया", "आ गयी", "आ गई",
]  # fmt: skip
BOOKED = [
    "booked", "booking done", "book done",
    "book chesanu", "book chesa", "book chesam", "book chesamu", "book chesaru", "book ayindi", "book aindi",
    "book kiya", "book kar diya", "book kardiya", "book ho gaya", "book karaya",
    "బుక్ చేశాను", "బుక్ చేసాను", "బుక్ చేశాం", "బుక్ చేశాము", "బుక్ చేశారు", "బుక్ అయింది", "బుక్ అయ్యింది",
    "बुक किया", "बुक कर दिया", "बुक हो गया", "बुक कराया",
]  # fmt: skip
FINISHED = [
    "finished", "empty", "no water", "water over", "water is over",
    "ayipoyayi", "aipoyayi", "ayipoyindi", "aipoyindi", "ayipoindi", "aipoindi", "ayipoinayi", "aipoinayi",
    "khatam", "khatm", "khali", "khaali", "khatam ho gaya", "khatm ho gaya", "khali ho gaya",
    "అయిపోయాయి", "అయిపోయింది", "అయిపోయినాయి", "ఖాళీ", "ఖాళీ అయింది",
    "खत्म", "ख़त्म", "खाली", "खत्म हो गया", "ख़त्म हो गया", "खाली हो गई", "खाली हो गया",
]  # fmt: skip
PRIVATE = ["private", "praivet", "ప్రైవేట్", "ప్రైవేటు", "प्राइवेट", "निजी"]

# Words that change nothing. Any other word could, like "not", "tomorrow", "almost" or "bill".
HARMLESS = [
    *POLITE,
    "sump", "sumplo", "level", "water", "neellu", "neelu", "nillu", "neeru", "pani", "paani",
    "there", "is", "a", "the", "i", "we", "of", "in", "with", "now", "ippudu", "ab", "abhi",
    "lo", "unnayi", "unnai", "undi", "mein", "main", "me", "ka", "ki", "hai", "hain",
    "సంపు", "సంపులో", "నీళ్లు", "నీళ్ళు", "నీరు", "మట్టం", "ఇప్పుడు", "ఉన్నాయి", "ఉంది",
    "टंकी", "संप", "में", "पानी", "स्तर", "अब", "अभी", "का", "की", "है", "हैं",
]  # fmt: skip
QUESTION_STARTS = ("is", "has", "have", "are", "did")

FEET = "feet|foot|ft|adugulu|adugula|adugu|అడుగులు|అడుగుల|అడుగు|ఫీట్లు|ఫీట్|ఫీట్ల|फीट|फ़ीट|फुट|फ़ुट|'"
INCHES = 'inches|inch|angulalu|అంగుళాలు|అంగుళాల|ఇంచులు|इंच|"'
LITRES = "litres|liters|litre|liter|ltrs|ltr|lts|l|లీటర్లు|లీటర్ల|లీటర్|लीटर"
THOUSAND = "k|thousand|velu|hazaar|hazar|వేలు|వేల|हजार|हज़ार"

SMALLEST_TANKER, BIGGEST_TANKER = 500, 50_000  # litres; any other number means something else


def tidy(text):
    """Lower case, the same spelling for the same letter, and digits as 0 to 9 in every script."""
    text = unicodedata.normalize("NFC", text).lower()
    text = "".join(" money " if unicodedata.category(c) == "Sc" else c for c in text)  # like a rupee sign
    text = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)
    return re.sub("[’‘′`]", "'", re.sub("[“”″]", '"', text))


def words_only(text):
    """The words with one space around each, so that whole words can be found."""
    kept = "".join(" " if unicodedata.category(c)[0] in "PSZC" else c for c in tidy(text))
    return f" {' '.join(kept.split())} "


def has_any(words, phrases):
    return any(words_only(phrase) in words for phrase in phrases)


def take_out(words, phrases):
    """Were some of these phrases there? And the words that are left without them."""
    left = words
    for phrase in sorted(phrases, key=len, reverse=True):  # "khatam ho gaya" before "khatam"
        while words_only(phrase) in left:
            left = left.replace(words_only(phrase), " ", 1)
    return left != words, left


def is_private(text):
    """C4: a tanker comes from the water board unless the message says "private"."""
    return has_any(words_only(text), PRIVATE)


def read_message(text):
    """The meaning of one message, or None."""
    _, without_polite_words = take_out(words_only(text), POLITE)
    if without_polite_words in map(words_only, YES):
        return Meaning("yes")
    if without_polite_words in map(words_only, NO):
        return Meaning("no")
    if "?" in text or words_only(text).split()[:1] and words_only(text).split()[0] in QUESTION_STARTS:
        return None

    feet, rest = take_feet(tidy(text))
    litres, rest = take_litres(rest)
    said, everything_known = topics(words_only(rest))
    if not everything_known or len(feet) + len(litres) > 1:
        return None
    if feet:
        return Meaning("level", feet=feet[0]) if not said and feet[0] is not None else None
    if said == {"tanker", "came"}:
        return Meaning("arrived", litres=litres[0] if litres else None) if all(map(is_tanker_size, litres)) else None
    if litres:
        return None
    kinds = {frozenset({"tanker", "booked"}): "booked", frozenset({"tap", "came"}): "tap", frozenset({"finished"}): "finished"}
    kind = kinds.get(frozenset(said))
    return Meaning(kind) if kind else None


def topics(words):
    """What the message is about, and whether every single word is known."""
    said = set()
    groups = {"tanker": TANKER, "tap": TAP, "came": CAME, "booked": BOOKED, "finished": FINISHED}
    for name, phrases in groups.items():
        found, words = take_out(words, phrases)
        if found:
            said.add(name)
    _, words = take_out(words, PRIVATE + HARMLESS)
    return said, not words.strip()


def take_feet(text):
    """M4: the water levels in feet, and the text without them. 4 feet 14 inches is impossible, so None."""
    number = r"(?<![\d.,-])(-?\d+(?:\.\d+)?)\s*"
    feet, inches = f"(?:{tidy(FEET)})(?![a-z])", f"(?:{tidy(INCHES)})(?![a-z])"
    with_feet = rf"{number}{feet}(?:\s*(\d+(?:\.\d+)?)\s*(?:{inches}|in\b))?"
    levels = []
    for whole, part in re.findall(with_feet, text):
        inch = float(part or 0)
        levels.append(float(whole) + inch / 12 if inch < 12 else None)
    if levels:
        return levels, re.sub(with_feet, " ", text)
    only_inches = number + inches
    return [float(inch) / 12 for inch in re.findall(only_inches, text)], re.sub(only_inches, " ", text)


def take_litres(text):
    """M5: the numbers in the text, and the text without them."""
    unit = rf"(?:\s*(?:{tidy(LITRES)})(?![a-z]))?"
    number = rf"(?<![\d.,-])(\d{{1,3}}(?:,\d{{2,3}})+|\d+)(?!\d|\.\d)(?:\s*({tidy(THOUSAND)})(?![a-z]))?{unit}"
    sizes = [int(digits.replace(",", "")) * (1_000 if thousand else 1) for digits, thousand in re.findall(number, text)]
    return sizes, re.sub(number, " ", text)


def is_tanker_size(litres):
    return SMALLEST_TANKER <= litres <= BIGGEST_TANKER


def read_litres(text):
    """The one tanker size in a text that says nothing else, or None."""
    sizes, rest = take_litres(tidy(text))
    _, everything_known = topics(words_only(rest))
    return sizes[0] if everything_known and len(sizes) == 1 and is_tanker_size(sizes[0]) else None


def read_size(text):
    """The answer to "5,000 or 10,000 litres?". A short 5 or 10 is clear enough."""
    return {"5": 5_000, "10": 10_000}.get(words_only(text).strip()) or read_litres(text)


def read_bare_number(text):
    """The answer to "How many feet?", or None."""
    text = tidy(text).strip()
    return float(text) if re.fullmatch(r"\d+(\.\d+)?", text) else None


def without_no(text):
    """For "no, 5 feet": the part after "no". None when the text does not start with a "no"."""
    for word in NO:
        found = re.match(rf"\W*{re.escape(tidy(word))}(?![\w])[\s,.:;-]*(.*)", tidy(text), re.DOTALL)
        if found:
            return found.group(1)
    return None


def is_denial(text):
    return has_any(words_only(text), [*NO, "not"])
