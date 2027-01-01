from typing import Annotated

from fastapi import APIRouter, Header

from app.api_v1.dependencies import Current
from app.models.tables import Booking
from app.repositories.demo import scoped
from app.schemas.v1 import (
    Confirm,
    Identifier,
    Order,
    Recommendation,
    Transition,
    Vendor,
)
from app.services import bookings, planning

router = APIRouter()


@router.get("/suppliers")
def suppliers(c: Current) -> list[Vendor]:
    return [planning.vendor(s) for s in c.apt.suppliers]


@router.post("/recommendations")
def recommendations(c: Current) -> Recommendation:
    """Issue ten-minute server-priced quotes when booking is appropriate."""
    return planning.recommend(c.db, c.apt, c.models)


@router.post("/bookings")
def confirm(
    body: Confirm,
    c: Current,
    key: Annotated[str, Header(alias="Idempotency-Key", pattern=r"^[a-zA-Z0-9_-]{8,100}$")],
) -> Order:
    """Confirm an eligible quote. Retry with the same key and quote."""
    return bookings.order(bookings.confirm(c.db, c.apt, c.models, body.quote_id, key))


@router.get("/bookings")
def list_bookings(c: Current) -> list[Order]:
    query = scoped(Booking, c.apt).order_by(Booking.created_at.desc())
    return [bookings.order(b) for b in c.db.scalars(query)]


@router.get("/bookings/{booking_id}")
def get_booking(booking_id: Identifier, c: Current) -> Order:
    return bookings.order(bookings.lookup(c.db, c.apt, booking_id))


@router.patch("/bookings/{booking_id}/status")
def set_status(
    booking_id: Identifier,
    body: Transition,
    c: Current,
    supplier_token: Annotated[
        str | None, Header(alias="X-Supplier-Token", description="Required except when cancelling.")
    ] = None,
) -> Order:
    if body.status != "cancelled":
        c.require_supplier(supplier_token)
    booking = bookings.lookup(c.db, c.apt, booking_id)
    return bookings.order(bookings.transition(c.db, c.apt, booking, body.status))
