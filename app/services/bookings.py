from app.models.tables import (
    Booking,
    Expenditure,
    History,
    Notification,
    Quote,
    Reading,
)
from app.repositories.demo import active_booking, scoped
from app.services.errors import DemoError
from app.services.planning import exclusions, plan
from app.utils.time import now, utc

TRANSITIONS = {
    "pending": {"accepted", "rejected", "cancelled"},
    "accepted": {"en_route", "cancelled"},
    "en_route": {"delivered"},
}


def order(b):
    return {
        "booking_id": b.id,
        "quote_id": b.quote_id,
        "supplier_id": b.quote.tanker.supplier_id,
        "litres": b.quote.tanker.litres,
        "price_paise": b.quote.price_paise,
        "status": b.status,
        "created_at": utc(b.created_at),
        "history": [{"status": h.status, "changed_at": utc(h.changed_at)} for h in b.history],
    }


def lookup(db, apt, booking_id):
    booking = db.scalar(scoped(Booking, apt, id=booking_id))
    if not booking:
        raise DemoError("Booking not found", 404)
    return booking


def record(db, apt, booking, status):
    # Set both constrained columns before a lazy history load can trigger autoflush.
    booking.status = status
    if status not in TRANSITIONS:
        booking.active = None
    booking.history.append(History(status=status))
    db.add(Notification(apartment_id=apt.id, message=f"Booking {booking.id} is {status}."))
    db.flush()


def confirm(db, apt, models, quote_id, key):
    existing = db.scalar(scoped(Booking, apt, idempotency_key=key))
    if existing:
        if existing.quote_id != quote_id:
            raise DemoError("Idempotency key already used for a different quote")
        return existing
    quote = db.scalar(scoped(Quote, apt, id=quote_id))
    if not quote:
        raise DemoError("Quote not found", 404)
    if quote.expires_at <= now():
        raise DemoError("Quote expired")
    if active_booking(db, apt) or db.scalar(scoped(Booking, apt, quote_id=quote_id)):
        raise DemoError("Already booked")
    supplier = next((s for s in apt.suppliers if s.id == quote.tanker.supplier_id), None)
    forecast, _ = plan(db, apt, models)
    if (
        not supplier
        or quote.price_paise != quote.tanker.price_paise
        or forecast["hours_to_reserve"] > 12
        or exclusions(apt, supplier, forecast)
    ):
        raise DemoError("Conditions changed. Request fresh quotes.")
    booking = Booking(apartment_id=apt.id, quote=quote, idempotency_key=key)
    db.add(booking)
    db.flush()
    record(db, apt, booking, "pending")
    return booking


def transition(db, apt, booking, status):
    if status not in TRANSITIONS.get(booking.status, set()):
        raise DemoError(f"Cannot move from {booking.status} to {status}")
    if status == "rejected":
        supplier = next(s for s in apt.suppliers if s.id == booking.quote.tanker.supplier_id)
        supplier.available = False
    if status == "delivered":
        tank = apt.tank
        after = tank.available_litres + booking.quote.tanker.litres
        if after > tank.capacity_litres:
            raise DemoError("Delivery would exceed tank capacity")
        tank.available_litres = after
        db.add(Reading(tank_id=tank.id, source="tanker_delivery", available_litres=after))
        db.add(
            Expenditure(
                apartment_id=apt.id, booking_id=booking.id, price_paise=booking.quote.price_paise
            )
        )
    record(db, apt, booking, status)
    return booking


def accelerate(db, apt):
    booking = active_booking(db, apt)
    if not booking or booking.status == "pending":
        raise DemoError("An accepted booking is required")
    if booking.status == "accepted":
        transition(db, apt, booking, "en_route")
    transition(db, apt, booking, "delivered")
