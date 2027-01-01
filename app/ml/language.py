"""Synthetic utterances. Text after the divider is reserved for evaluation."""

import csv
import re
import unicodedata

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from app.ml.paths import INTENTS, SEED

SAMPLES = {
    "book_tanker": (
        "book a water tanker|order tanker now|need 5000 litres tanker|send water truck|book tanker urgently|tanker book karo|pani ka tanker chahiye|टैंकर बुक करो|पानी का टैंकर मंगाओ|टैंकर चाहिए|ట్యాంకర్ బుక్ చేయండి|నీటి ట్యాంకర్ కావాలి|tanker kavali|tanker book cheyyi|ట్యాంకర్ పంపండి",
        "can you order a tanker|जल्दी टैंकर भेजो|నీళ్ల ట్యాంకర్ బుక్ చెయ్యి",
    ),
    "check_water_level": (
        "check water level|how much water is left|water level now|tank level|remaining water|how full is the tank|kitna pani hai|pani kitna bacha hai|कितना पानी बचा है|पानी का स्तर बताओ|टंकी में कितना पानी है|నీళ్లు ఎంత ఉన్నాయి|నీరు ఎంత మిగిలింది|నీటి స్థాయి|neellu entha unnayi|water entha undi",
        "show me the tank level|पानी कितना बचा|ఎంత నీరు ఉంది",
    ),
    "check_remaining_time": (
        "how long will water last|time remaining|how many hours left|when will water run out|water shortage time|kitna time bacha hai|pani kab khatam hoga|कितना समय बचा है|पानी कब खत्म होगा|कितने घंटे बचे हैं|ఎంత సమయం ఉంది|నీళ్లు ఎప్పుడు అయిపోతాయి|ఇంకా ఎన్ని గంటలు|entha sepu|enni gantalu",
        "hours of water remaining|पानी कितने घंटे चलेगा|ఎంత సేపు వస్తాయి నీళ్లు",
    ),
    "compare_prices": (
        "compare prices|compare tanker costs|show quotes|cheapest tanker|tanker price|what is the cost|tanker rates|tanker ka daam|kitne paise|टैंकर का दाम|कीमत बताओ|सस्ता टैंकर|भाव तुलना करो|ధరలు పోల్చండి|ట్యాంకర్ ధర ఎంత|చౌక ట్యాంకర్|tanker rate entha",
        "list tanker prices|टैंकर की कीमत क्या है|ధర చూపించు",
    ),
    "track_booking": (
        "track booking|where is my tanker|track my order|booking status|delivery status|tanker arrival|tanker kaha hai|टैंकर कहाँ है|बुकिंग की स्थिति|टैंकर कब आएगा|ట్యాంకర్ ఎక్కడ ఉంది|బుకింగ్ స్థితి|ఎప్పుడు వస్తుంది ట్యాంకర్|tanker ekkada|tanker eppudu vastundi",
        "track my delivery|मेरी बुकिंग कहाँ है|ట్యాంకర్ ఎక్కడికి వచ్చింది",
    ),
    "report_water_level": (
        "tank is half full|water level is 50%|tank at 25 percent|tank has 5000 litres|report water level|tank full|tank empty|tank aadha hai|टंकी आधी भरी है|टंकी खाली है|टंकी में ५० प्रतिशत पानी है|ట్యాంక్ సగం ఉంది|ట్యాంక్ ఖాళీ|నీళ్లు 50 శాతం ఉన్నాయి|tank lo 3000 litres",
        "level is at 45%|टंकी आधी है|ట్యాంక్ 40 శాతం నిండింది",
    ),
    "cancel_request": (
        "cancel request|cancel booking|stop the order|cancel tanker|cancel my order|cancel karo|booking hatao|बुकिंग रद्द करो|टैंकर कैंसल करो|ऑर्डर रद्द|రద్దు చేయండి|బుకింగ్ రద్దు|ట్యాంకర్ క్యాన్సిల్|cancel cheyyi",
        "cancel my tanker request|मेरी बुकिंग रद्द करें|ఆర్డర్ రద్దు చేయి",
    ),
    "check_consumption": (
        "check consumption|water usage|daily consumption|how much water did we use|show usage today|water used|pani ka istemal|पानी की खपत|कितना पानी इस्तेमाल हुआ|पानी कितना खर्च हुआ|నీటి వినియోగం|ఎంత నీరు వాడాము|neellu entha vadam|usage chupinchu",
        "yesterday water consumption|आज की खपत बताओ|ఈ రోజు వినియోగం ఎంత",
    ),
    "report_leakage": (
        "report leakage|water leak|pipe leaking|water loss|suspected leak|tank leakage|pani leak ho raha|पानी लीक हो रहा है|पाइप में रिसाव|पानी बह रहा है|నీరు లీక్ అవుతోంది|పైపు లీకేజీ|నీళ్లు కారుతున్నాయి|neellu leak avutunnayi",
        "there is a leaking tank|टंकी में रिसाव है|లీకేజీ ఉంది",
    ),
    "unknown": (
        "hello|pizza order|book a taxi|book a ticket|play music|weather today|tell me a joke|what time is it|book flight|hi|how are you|नमस्ते|गाना बजाओ|मौसम|హలో|సినిమా టికెట్|పాట పాడు|thank you",
        "order pizza now|बस टिकट बुक करो|వాతావరణం చెప్పు",
    ),
}

RULES = {
    "cancel_request": "cancel|रद्द|कैंसल|రద్దు|క్యాన్సిల్",
    "report_leakage": "leak|रिसाव|लीक|లీక్|లీకేజీ|కారుతున్న",
    "track_booking": "track|status|where|कहाँ|ఎక్కడ|ekkada",
    "compare_prices": "price|cost|cheap|rate|कीमत|दाम|ధర",
    "check_consumption": "usage|consumption|used|खपत|వినియోగం",
    "check_remaining_time": "how long|hours|time remaining|समय|घंटे|समయం|గంటలు",
    "book_tanker": r"(?=.*(?:tanker|टैंकर|ట్యాంకర్))(?=.*(?:book|order|बु|बुक|బుక్|కావాలి))",
    "report_water_level": "%|percent|half|आधी|సగం|శాతం",
    "check_water_level": "level|how much|कितना पानी|నీళ్లు ఎంత",
}


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(
        "".join(
            str(unicodedata.decimal(c))
            if c.isdecimal()
            else " "
            if c in "?!।,;:।" or unicodedata.category(c) == "Cf"
            else c
            for c in text
        ).split()
    )


def language(text):
    if re.search("[ఀ-౿]", text) or re.search(
        r"\b(cheyyi|chey|cheyandi|kavali|neellu|entha|ekkada|chupinchu|undi|gantalu|tank lo|ventane)\b",
        text,
    ):
        return "te"
    if re.search("[ऀ-ॿ]", text) or re.search(
        r"\b(karo|pani|paani|bacha|hai|kitna|chahiye|jaldi|kahan)\b", text
    ):
        return "hi"
    return "en"


def baseline(text):
    return next((name for name, pattern in RULES.items() if re.search(pattern, text)), "unknown")


def classify(model, text, threshold=0.42):
    probs = model.predict_proba([text])[0]
    first, second = probs.argsort()[-2:][::-1]
    score = float(probs[first])
    intent = str(model.classes_[first])
    if score < threshold or score - probs[second] < 0.12:
        intent = "unknown"
    return intent, round(score, 4)


def train_language():
    train, test = [], []
    for intent, (seen, unseen) in SAMPLES.items():
        for phrase in seen.split("|"):
            text = normalize(phrase)
            prefix = {"en": "please", "hi": "कृपया", "te": "దయచేసి"}[language(text)]
            train.extend([(text, intent), (prefix + " " + text, intent)])
        test.extend((normalize(p), intent) for p in unseen.split("|"))
    with INTENTS.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("text", "intent", "language", "split"))
        for samples, split in [(train, "train"), (test, "test")]:
            writer.writerows((t, i, language(t), split) for t, i in samples)
    model = make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5)),
        LogisticRegression(alpha=1 / 35, max_iter=400, random_state=SEED),
    )
    model.fit(*zip(*train))
    return model, {
        "train_count": len(train),
        "test_count": len(test),
        "rules_accuracy": sum(baseline(t) == i for t, i in test) / len(test),
        "classifier_accuracy": sum(classify(model, t)[0] == i for t, i in test) / len(test),
    }
