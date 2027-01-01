import re

from app.ml.language import classify, language, normalize

REPLIES = {
    "book_tanker": (
        "review_quotes",
        "Review quotes and confirm a booking separately.",
        "ధరలు చూసి బుకింగ్‌ను విడిగా నిర్ధారించండి.",
        "भाव देखें और बुकिंग की अलग से पुष्टि करें।",
    ),
    "check_water_level": (
        "show_home",
        "Check the current tank level.",
        "ట్యాంక్ స్థాయి చూడండి.",
        "टंकी का स्तर देखें।",
    ),
    "check_remaining_time": (
        "show_predictions",
        "Check the estimated time to reserve.",
        "నిల్వకు మిగిలిన సమయం చూడండి.",
        "सुरक्षित भंडार तक बचा समय देखें।",
    ),
    "compare_prices": ("review_quotes", "Compare available prices.", "ధరలు పోల్చండి.", "कीमतों की तुलना करें।"),
    "track_booking": ("list_bookings", "Check booking status.", "బుకింగ్ స్థితి చూడండి.", "बुकिंग की स्थिति देखें।"),
    "report_water_level": (
        "review_reading",
        "Verify the reading before saving.",
        "నమోదుకు ముందు స్థాయి తనిఖీ చేయండి.",
        "दर्ज करने से पहले स्तर जाँचें।",
    ),
    "cancel_request": (
        "review_cancellation",
        "Review the booking before cancelling.",
        "రద్దు చేసే ముందు బుకింగ్ చూడండి.",
        "रद्द करने से पहले बुकिंग देखें।",
    ),
    "check_consumption": ("show_analytics", "View water usage.", "నీటి వినియోగం చూడండి.", "पानी की खपत देखें।"),
    "report_leakage": (
        "inspect",
        "Ask maintenance to check for possible leaks.",
        "లీకేజీ ఉందేమో తనిఖీ చేయించండి.",
        "संभावित रिसाव की जाँच करवाएँ।",
    ),
    "unknown": ("clarify", "Please rephrase the water request.", "దయచేసి మళ్లీ చెప్పండి.", "कृपया फिर से बताएं।"),
}


def interpret(models, command):
    text = normalize(re.sub(r"(?<=\d),(?=\d{3}\b)", "", command.text))
    lang = command.language or language(text)
    intent, confidence = classify(models["classifier"], text)
    qty = re.search(r"(?<![\d.-])(\d+)\s*(?:l(?:itre|iter|tr)?s?\b|लीटर|లీట)", text)
    pct = re.search(r"(?<![\d.-])(\d+)\s*(?:%|percent|प्रतिशत|శాతం)", text)
    half = re.search("half|aadha|आधी|సగం", text)
    quarter = re.search(r"\bquarter\b|चौथाई|పావు", text)
    percent = int(pct[1]) if pct else (50 if half else 25 if quarter else None)
    litres = int(qty[1]) if qty else None
    if (percent is not None and percent > 100) or (litres is not None and not 0 < litres <= 20000):
        intent, percent, litres = "unknown", None, None
    elif percent is not None and intent == "check_water_level":
        intent = "report_water_level"
    if re.search(r"\b(don't|do not|never|mat)\b|मत करो|వద్దు", text):
        intent = "unknown"
    urgent = re.search(r"urgent|now|asap|immediate|emergency|jaldi|ventane|तुरंत|जल्दी|వెంటనే|త్వరగా", text)
    response = REPLIES[intent]
    return {
        "intent": intent,
        "confidence": confidence,
        "suggested_action": response[0],
        "localized_response": response[{"en": 1, "te": 2, "hi": 3}[lang]],
        "entities": {
            "language": lang,
            "quantity_litres": litres,
            "water_percentage": percent,
            "urgency": "urgent" if urgent else "normal",
        },
    }
