from datetime import timedelta

from app.ml.predict import predict
from app.models.tables import Quote
from app.repositories.demo import active_booking, usage
from app.utils.time import now, utc


def vendor(s):
    truck = s.tanker
    return {
        "supplier_id": s.id,
        "name": s.name,
        "available": s.available,
        "suitable": s.suitable,
        "reliability": s.reliability,
        "litres": truck.litres,
        "price_paise": truck.price_paise,
        "delivery_minutes": truck.delivery_minutes,
    }


def exclusions(apt, supplier, forecast):
    truck, tank = supplier.tanker, apt.tank
    checks = [
        (not tank.device.online, "sensor offline"),
        (not supplier.available, "unavailable"),
        (not supplier.suitable, "unsuitable water"),
        (supplier.reliability < 0.9, "reliability below 90%"),
        (truck.litres + tank.available_litres > tank.capacity_litres, "insufficient storage"),
        (truck.price_paise > apt.budget_paise, "over budget"),
        (truck.delivery_minutes > forecast["hours_to_reserve"] * 60, "arrives after reserve"),
    ]
    return [reason for excluded, reason in checks if excluded]


def plan(db, apt, models, mode=None):
    forecast = predict(models, apt, usage(db, apt), mode or apt.mode)
    options = [vendor(s) | {"reasons": exclusions(apt, s, forecast)} for s in apt.suppliers]
    options.sort(key=lambda o: (bool(o["reasons"]), o["price_paise"], o["delivery_minutes"]))
    eligible = [o for o in options if not o["reasons"]]
    if eligible:
        forecast["book_by"] = forecast["reserve_at"] - timedelta(minutes=eligible[0]["delivery_minutes"])
    return forecast, options


def recommend(db, apt, models):
    forecast, options = plan(db, apt, models)
    best = None
    if active_booking(db, apt):
        decision, reason = "wait", "Track the existing booking before ordering again."
    elif not apt.tank.device.online:
        decision, reason = "needs_help", "Sensor offline. Verify the level manually before ordering."
    elif forecast["hours_to_reserve"] > 12 or all(
        "insufficient storage" in o["reasons"] for o in options
    ):
        decision, reason = "wait", "Recheck when storage is available and reserve is within 12 hours."
    elif options[0]["reasons"]:
        decision, reason = (
            "needs_help",
            "No eligible delivery before reserve. Contact the apartment manager.",
        )
    else:
        decision = "offer"
        trucks = {s.id: s.tanker for s in apt.suppliers}
        for option in options:
            if option["reasons"]:
                continue
            truck = trucks[option["supplier_id"]]
            quote = Quote(
                apartment_id=apt.id,
                tanker_id=truck.id,
                price_paise=truck.price_paise,
                expires_at=now() + timedelta(minutes=10),
            )
            db.add(quote)
            db.flush()
            option.update(quote_id=quote.id, expires_at=utc(quote.expires_at))
        first = options[0]
        best = first["quote_id"]
        reason = (
            f"{first['name']} is the cheapest eligible supplier at ₹{first['price_paise'] / 100:,.2f}. "
            f"Delivery takes {first['delivery_minutes']} minutes. "
            f"Reserve is {forecast['hours_to_reserve']:.2f} hours away."
        )
        for o in options:
            if o["reasons"]:
                reason += f" {o['name']} excluded ({', '.join(o['reasons'])})."
    return {
        "decision": decision,
        "explanation": reason,
        "recommended_quote_id": best,
        "forecast": forecast,
        "suppliers": options,
    }
