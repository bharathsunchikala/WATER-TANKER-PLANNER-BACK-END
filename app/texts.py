"""Every sentence the server says, in 3 languages, and how times and numbers look.

The Telugu and Hindi must be checked by a native speaker before the link is shared (SPEC.md, D4).
"""

from datetime import timedelta

from app.forecast import INDIA

LANGUAGES = ("en", "te", "hi")

TEXTS = {
    "voice_retry": {
        "en": "I couldn't use that voice note. Please type your message.",
        "te": "వాయిస్ మెసేజ్ అర్థం కాలేదు. దయచేసి మీ సందేశాన్ని టైప్ చేయండి.",
        "hi": "वॉइस मैसेज समझ नहीं आया। कृपया अपना संदेश टाइप करें।",
    },
    "voice_confirm": {
        "en": "Please type your reply.",
        "te": "దయచేసి మీ సమాధానాన్ని టైప్ చేయండి.",
        "hi": "कृपया अपना जवाब टाइप करें।",
    },
    # The main line (SPEC.md, section 5)
    "new_level": {
        "en": "Please send a new level",
        "te": "దయచేసి కొత్త నీటి మట్టం పంపండి",
        "hi": "कृपया पानी का नया स्तर भेजें",
    },
    "finished": {
        "en": "Water finished. Book now",
        "te": "నీళ్లు అయిపోయాయి. ఇప్పుడే బుక్ చేయండి",
        "hi": "पानी खत्म हो गया। अभी बुक करें",
    },
    "finished_booked": {
        "en": "Water finished. Tanker expected by {time}",
        "te": "నీళ్లు అయిపోయాయి. ట్యాంకర్ {time} లోపు రావచ్చు",
        "hi": "पानी खत्म हो गया। टैंकर {time} तक आ सकता है",
    },
    "finished_booked_past": {
        "en": "Water finished. The tanker was expected by {time}",
        "te": "నీళ్లు అయిపోయాయి. ట్యాంకర్ {time} లోపు రావాల్సింది",
        "hi": "पानी खत्म हो गया। टैंकर को {time} तक आना था",
    },
    "booked": {
        "en": "Tanker booked. Expected by {time}",
        "te": "ట్యాంకర్ బుక్ అయింది. {time} లోపు రావచ్చు",
        "hi": "टैंकर बुक हो गया। {time} तक आ सकता है",
    },
    "booked_past": {
        "en": "Tanker booked. It was expected by {time}",
        "te": "ట్యాంకర్ బుక్ అయింది. {time} లోపు రావాల్సింది",
        "hi": "टैंकर बुक हो गया। उसे {time} तक आना था",
    },
    "not_enough": {
        "en": "Not enough data yet",
        "te": "ఇంకా సరిపడా సమాచారం లేదు",
        "hi": "अभी पूरी जानकारी नहीं है",
    },
    "book_now": {
        "en": "Book now",
        "te": "ఇప్పుడే బుక్ చేయండి",
        "hi": "अभी बुक करें",
    },
    "book_by": {
        "en": "Book by {time}",
        "te": "{time} లోపు బుక్ చేయండి",
        "hi": "{time} तक बुक करें",
    },
    # The smaller lines below it
    "why_old": {
        "en": "The last level is from {time}. That is over 48 hours ago.",
        "te": "చివరి మట్టం పంపిన సమయం: {time}. అప్పటి నుండి 48 గంటలు దాటింది.",
        "hi": "पिछला स्तर {time} का है। उसे 48 घंटे से ज़्यादा हो गए।",
    },
    "why_tap": {
        "en": "Tap water came after the last level, so we don't know how full the sump is.",
        "te": "చివరి మట్టం తర్వాత నల్లా నీళ్లు వచ్చాయి, కాబట్టి సంపులో ఎంత నీరు ఉందో తెలియదు.",
        "hi": "पिछले स्तर के बाद नल का पानी आया, इसलिए टंकी में कितना पानी है, पता नहीं।",
    },
    "readings_missing": {
        "en": "Levels still needed: {count}.",
        "te": "ఇంకా కావలసిన నీటి మట్టాలు: {count}.",
        "hi": "पानी के इतने स्तर और चाहिए: {count}।",
    },
    "days_missing": {
        "en": "Days with good readings still needed: {count}.",
        "te": "సరైన రీడింగులు ఉన్న రోజులు ఇంకా కావాలి: {count}.",
        "hi": "सही रीडिंग वाले इतने दिन और चाहिए: {count}।",
    },
    "runs_out": {
        "en": "The water will finish {range}.",
        "te": "నీళ్లు {range} అయిపోతాయి.",
        "hi": "पानी {range} खत्म होगा।",
    },
    "pump_stops": {
        "en": "The water is down to where the pump stops.",
        "te": "నీరు పంపు అందుకోలేని మట్టానికి చేరింది.",
        "hi": "पानी इतना कम है कि पंप नहीं खींच सकता।",
    },
    "delay": {
        "en": "A tanker takes about {hours} hours to come. We add 12 hours to be safe.",
        "te": "ట్యాంకర్ రావడానికి సుమారు {hours} గంటలు పడుతుంది. జాగ్రత్త కోసం 12 గంటలు కలుపుతాము.",
        "hi": "टैंकर आने में लगभग {hours} घंटे लगते हैं। सावधानी के लिए हम 12 घंटे जोड़ते हैं।",
    },
    "small_sump": {
        "en": "Even a full sump lasts only {full} hours here. A tanker needs {hours} hours, and we add 12 to be safe. "
        "So book the next tanker as soon as one has come.",
        "te": "ఇక్కడ నిండు సంపు కూడా {full} గంటలే వస్తుంది. ట్యాంకర్‌కు {hours} గంటలు కావాలి, "
        "జాగ్రత్తకు 12 గంటలు కలుపుతాము. కాబట్టి ఒక ట్యాంకర్ రాగానే తర్వాతి ట్యాంకర్ బుక్ చేయండి.",
        "hi": "यहाँ भरी हुई टंकी भी सिर्फ {full} घंटे चलती है। टैंकर को {hours} घंटे चाहिए, "
        "और सावधानी के लिए हम 12 घंटे जोड़ते हैं। इसलिए एक टैंकर आते ही अगला बुक करें।",
    },
    "may_finish_first": {
        "en": "The water may finish before the tanker comes.",
        "te": "ట్యాంకర్ వచ్చేలోపే నీళ్లు అయిపోవచ్చు.",
        "hi": "टैंकर आने से पहले पानी खत्म हो सकता है।",
    },
    "late": {
        "en": "The tanker is over 12 hours late. Did the tanker come?",
        "te": "ట్యాంకర్ 12 గంటలకు పైగా ఆలస్యమైంది. ట్యాంకర్ వచ్చిందా?",
        "hi": "टैंकर 12 घंटे से ज़्यादा लेट है। क्या टैंकर आ गया?",
    },
    "tap_days": {
        "en": "If tap water comes as usual, the water lasts about {days} days.",
        "te": "నల్లా నీళ్లు ఎప్పటిలా వస్తే, నీళ్లు సుమారు {days} రోజులు వస్తాయి.",
        "hi": "अगर नल का पानी हमेशा की तरह आए, तो पानी लगभग {days} दिन चलेगा।",
    },
    "tap_month": {
        "en": "If tap water comes as usual, the water lasts more than a month.",
        "te": "నల్లా నీళ్లు ఎప్పటిలా వస్తే, నీళ్లు ఒక నెలకు పైగా వస్తాయి.",
        "hi": "अगर नल का पानी हमेशा की तरह आए, तो पानी एक महीने से ज़्यादा चलेगा।",
    },
    "tap_covers": {
        "en": "If tap water comes as usual, it covers all the water you use.",
        "te": "నల్లా నీళ్లు ఎప్పటిలా వస్తే, మీ వాడకానికి అవే సరిపోతాయి.",
        "hi": "अगर नल का पानी हमेशा की तरह आए, तो वही आपके लिए काफ़ी है।",
    },
    # The drawing in words, for screen readers (SPEC.md, D5)
    "sump_unknown": {
        "en": "The sump is {full} feet deep. The water level is not known.",
        "te": "సంపు లోతు {full} అడుగులు. నీటి మట్టం తెలియదు.",
        "hi": "टंकी {full} फीट गहरी है। पानी का स्तर पता नहीं है।",
    },
    "sump_level": {
        "en": "The sump is {full} feet deep and has {feet} feet of water, about {litres} litres.",
        "te": "సంపు లోతు {full} అడుగులు. అందులో {feet} అడుగుల నీళ్లు, అంటే సుమారు {litres} లీటర్లు ఉన్నాయి.",
        "hi": "टंकी {full} फीट गहरी है। उसमें {feet} फीट, यानी लगभग {litres} लीटर पानी है।",
    },
    "sump_book_by": {
        "en": "Book a tanker when the water is down to {feet} feet.",
        "te": "నీళ్లు {feet} అడుగులకు తగ్గినప్పుడు ట్యాంకర్ బుక్ చేయండి.",
        "hi": "जब पानी {feet} फीट रह जाए, तब टैंकर बुक करें।",
    },
    "sump_pump_stops": {
        "en": "The pump stops at {feet} feet.",
        "te": "{feet} అడుగుల దగ్గర పంపు ఆగిపోతుంది.",
        "hi": "{feet} फीट पर पंप रुक जाता है।",
    },
    # The conversation (SPEC.md, section 3)
    "right": {"en": "Is that right?", "te": "ఇది సరైనదేనా?", "hi": "क्या यह सही है?"},
    "heard_level": {
        "en": "{feet} feet of water in the sump.",
        "te": "సంపులో {feet} అడుగుల నీళ్లు ఉన్నాయి.",
        "hi": "टंकी में {feet} फीट पानी है।",
    },
    "heard_booked": {
        "en": "You booked a tanker.",
        "te": "మీరు ట్యాంకర్ బుక్ చేశారు.",
        "hi": "आपने टैंकर बुक किया।",
    },
    "heard_arrived": {
        "en": "A tanker came with {litres} litres.",
        "te": "{litres} లీటర్ల ట్యాంకర్ వచ్చింది.",
        "hi": "{litres} लीटर का टैंकर आया।",
    },
    "heard_private": {
        "en": "A private tanker came with {litres} litres.",
        "te": "{litres} లీటర్ల ప్రైవేట్ ట్యాంకర్ వచ్చింది.",
        "hi": "{litres} लीटर का प्राइवेट टैंकर आया।",
    },
    "heard_tap": {
        "en": "Municipal tap water came.",
        "te": "నల్లా నీళ్లు వచ్చాయి.",
        "hi": "नल का पानी आया।",
    },
    "heard_finished": {
        "en": "The water has finished.",
        "te": "నీళ్లు అయిపోయాయి.",
        "hi": "पानी खत्म हो गया।",
    },
    "saved": {"en": "Saved.", "te": "సేవ్ అయింది.", "hi": "सेव हो गया।"},
    "ok": {"en": "OK.", "te": "సరే.", "hi": "ठीक है।"},
    "not_saved": {
        "en": "OK, not saved. Please send it again.",
        "te": "సరే, సేవ్ చేయలేదు. దయచేసి మళ్లీ పంపండి.",
        "hi": "ठीक है, सेव नहीं किया। कृपया फिर से भेजें।",
    },
    "nothing_waiting": {
        "en": "There is nothing to save right now.",
        "te": "ఇప్పుడు సేవ్ చేయడానికి ఏమీ లేదు.",
        "hi": "अभी सेव करने के लिए कुछ नहीं है।",
    },
    "how_many_litres": {
        "en": "How much water came: 5,000 or 10,000 litres?",
        "te": "ఎన్ని నీళ్లు వచ్చాయి: 5,000 లేదా 10,000 లీటర్లు?",
        "hi": "कितना पानी आया: 5,000 या 10,000 लीटर?",
    },
    "how_many_feet": {
        "en": "How many feet of water are in the sump now?",
        "te": "ఇప్పుడు సంపులో ఎన్ని అడుగుల నీళ్లు ఉన్నాయి?",
        "hi": "अब टंकी में कितने फीट पानी है?",
    },
    "level_impossible": {
        "en": "The sump is {full} feet deep, so the level must be between 0 and {full} feet. How many feet of water?",
        "te": "సంపు లోతు {full} అడుగులు, కాబట్టి మట్టం 0 నుండి {full} అడుగుల మధ్య ఉండాలి. ఎన్ని అడుగుల నీళ్లు ఉన్నాయి?",
        "hi": "टंकी {full} फीट गहरी है, इसलिए स्तर 0 से {full} फीट के बीच होना चाहिए। कितने फीट पानी है?",
    },
    "level_after_tanker": {
        "en": "That is more than the sump had room for. How many feet of water are in it now?",
        "te": "సంపులో అంత ఖాళీ లేదు. ఇప్పుడు ఎన్ని అడుగుల నీళ్లు ఉన్నాయి?",
        "hi": "टंकी में इतनी जगह नहीं थी। अब उसमें कितने फीट पानी है?",
    },
    "level_after_tap": {
        "en": "When the tap water stops, please send the level.",
        "te": "నల్లా నీళ్లు ఆగిన తర్వాత, దయచేసి నీటి మట్టం పంపండి.",
        "hi": "नल का पानी रुकने पर कृपया पानी का स्तर भेजें।",
    },
    "did_tap_come": {
        "en": "The level went up, but no tanker or tap water was reported. Did tap water come?",
        "te": "నీటి మట్టం పెరిగింది, కానీ ట్యాంకర్ గానీ నల్లా నీళ్లు గానీ వచ్చినట్లు చెప్పలేదు. నల్లా నీళ్లు వచ్చాయా?",
        "hi": "पानी का स्तर बढ़ा है, पर टैंकर या नल के पानी की खबर नहीं मिली। क्या नल का पानी आया?",
    },
    "not_understood": {
        "en": "Sorry, I did not understand. Please send one thing at a time, like these:",
        "te": "క్షమించండి, అర్థం కాలేదు. దయచేసి ఒక్కసారి ఒక్క విషయమే పంపండి, ఇలా:",
        "hi": "माफ़ कीजिए, समझ नहीं आया। कृपया एक बार में एक ही बात भेजें, जैसे:",
    },
    "joined": {
        "en": "You are on the list now. Please send the first water level, for example: 4 feet",
        "te": "మీరు ఇప్పుడు జాబితాలో ఉన్నారు. మొదటి నీటి మట్టం పంపండి, ఉదాహరణకు: 4 అడుగులు",
        "hi": "अब आप सूची में हैं। कृपया पानी का पहला स्तर भेजें, जैसे: 4 फीट",
    },
    "data_deleted": {
        "en": "Your name and your WhatsApp ID are deleted. The water levels stay, because they are about the building.",
        "te": "మీ పేరు, మీ WhatsApp ID తొలగించాము. నీటి మట్టాలు ఉంటాయి, ఎందుకంటే అవి భవనానికి సంబంధించినవి.",
        "hi": "आपका नाम और आपकी WhatsApp ID हटा दी गई है। पानी के स्तर रहेंगे, क्योंकि वे इमारत के बारे में हैं।",
    },
    "too_many": {
        "en": "That was a lot of messages. Please try again in an hour.",
        "te": "చాలా సందేశాలు వచ్చాయి. దయచేసి ఒక గంట తర్వాత మళ్లీ ప్రయత్నించండి.",
        "hi": "बहुत सारे संदेश हो गए। कृपया एक घंटे बाद फिर कोशिश करें।",
    },
    # Buttons. Each one is also a message that the rules in messages.py understand.
    "yes": {"en": "yes", "te": "అవును", "hi": "हाँ"},
    "no": {"en": "no", "te": "కాదు", "hi": "नहीं"},
    "litres": {"en": "{litres} litres", "te": "{litres} లీటర్లు", "hi": "{litres} लीटर"},
}

EXAMPLES = {
    "en": [
        "sump lo 4 feet neellu unnayi",
        "tanker book chesanu",
        "tanker vachindi 10000 litres",
        "nalla neellu vachayi",
        "neellu ayipoyayi",
    ],
    "te": [
        "సంపులో 4 అడుగుల నీళ్లు ఉన్నాయి",
        "ట్యాంకర్ బుక్ చేశాను",
        "ట్యాంకర్ వచ్చింది 10000 లీటర్లు",
        "నల్లా నీళ్లు వచ్చాయి",
        "నీళ్లు అయిపోయాయి",
    ],
    "hi": [
        "टंकी में 4 फीट पानी है",
        "टैंकर बुक किया",
        "टैंकर आ गया 10000 लीटर",
        "नल का पानी आया",
        "पानी खत्म हो गया",
    ],
}

# How a time is put together: 6:00 PM today, but రేపు 6:00 PM and कल 6:00 PM
TIME = {"en": "{clock} {day}", "te": "{day} {clock}", "hi": "{day} {clock}"}
RANGE = {"en": "between {start} and {end}", "te": "{start} నుండి {end} మధ్య", "hi": "{start} और {end} के बीच"}
DATE = {"en": "on {weekday}, {day} {month}", "te": "{weekday}, {day} {month}", "hi": "{weekday}, {day} {month}"}

# Yesterday, today and tomorrow. Hindi has one word for two of them, so yesterday gets a longer name.
NEAR_DAYS = {
    "en": ("yesterday", "today", "tomorrow"),
    "te": ("నిన్న", "ఈరోజు", "రేపు"),
    "hi": ("बीते कल", "आज", "कल"),
}
WEEKDAYS = {
    "en": "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split(),
    "te": "సోమవారం మంగళవారం బుధవారం గురువారం శుక్రవారం శనివారం ఆదివారం".split(),
    "hi": "सोमवार मंगलवार बुधवार गुरुवार शुक्रवार शनिवार रविवार".split(),
}
MONTHS = {
    "en": "January February March April May June July August September October November December".split(),
    "te": "జనవరి ఫిబ్రవరి మార్చి ఏప్రిల్ మే జూన్ జూలై ఆగస్టు సెప్టెంబర్ అక్టోబర్ నవంబర్ డిసెంబర్".split(),
    "hi": "जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split(),
}


def say(language, key, **values):
    return TEXTS[key][language].format(**values)


def say_number(number):
    """D5: Indian style. The last 3 digits, then groups of 2: 3,39,508."""
    digits = str(round(number))
    groups = [digits[-3:]]
    digits = digits[:-3]
    while digits:
        groups.insert(0, digits[-2:])
        digits = digits[:-2]
    return ",".join(groups)


def say_decimal(number, places=2):
    """4.5 and not 4.50, 4 and not 4.0."""
    return f"{number:.{places}f}".rstrip("0").rstrip(".")


def say_clock(moment):
    """D5: 12-hour time, like 4:30 PM."""
    half = "AM" if moment.hour < 12 else "PM"
    return f"{moment.hour % 12 or 12}:{moment.minute:02} {half}"


def say_day(language, day, today):
    days_from_now = (day - today) // timedelta(days=1)
    if -1 <= days_from_now <= 1:
        return NEAR_DAYS[language][days_from_now + 1]
    weekday, month = WEEKDAYS[language][day.weekday()], MONTHS[language][day.month - 1]
    return DATE[language].format(weekday=weekday, day=day.day, month=month)


def say_time(language, moment, now):
    """For example: 6:00 PM today."""
    moment, now = moment.astimezone(INDIA), now.astimezone(INDIA)
    return TIME[language].format(clock=say_clock(moment), day=say_day(language, moment.date(), now.date()))


def say_range(language, start, end, now):
    """For example: between 2:00 PM and 6:30 PM tomorrow. A shared day is said only once."""
    start, end = start.astimezone(INDIA), end.astimezone(INDIA)
    first, last = say_time(language, start, now), say_time(language, end, now)
    if start.date() == end.date():
        if language == "en":
            first = say_clock(start)
        else:
            last = say_clock(end)
    return RANGE[language].format(start=first, end=last)
