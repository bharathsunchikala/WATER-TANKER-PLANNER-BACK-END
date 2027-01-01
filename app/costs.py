"""What the tankers of one month cost (SPEC.md, section 9)."""

from dataclasses import dataclass
from datetime import datetime

from app.forecast import INDIA


@dataclass(frozen=True)
class Prices:
    """In rupees."""

    for_5000: float
    for_10000: float

    def of(self, litres):
        """C1: other sizes cost in proportion to a 10,000 litre tanker."""
        return self.for_5000 if litres == 5_000 else litres / 10_000 * self.for_10000


BOARD_PRICES = Prices(for_5000=500, for_10000=1_000)  # C1: reported in February 2026, can be changed


@dataclass(frozen=True)
class Delivery:
    time: datetime
    litres: float
    private: bool  # C4


@dataclass(frozen=True)
class MonthCosts:
    """C3: in rupees. None means that a private price is missing (C2)."""

    tankers: int
    litres: float
    total: float | None
    per_flat: float | None
    if_all_board: float
    if_all_private: float | None


def month_costs(deliveries, month, board, private, flats):
    """The costs of one month, given as (year, month). `private` is None until the committee types a price."""
    deliveries = [delivery for delivery in deliveries if month_of(delivery.time) == month]
    some_private = any(delivery.private for delivery in deliveries)
    total = None
    if private or not some_private:
        total = sum((private if delivery.private else board).of(delivery.litres) for delivery in deliveries)
    return MonthCosts(
        tankers=len(deliveries),
        litres=sum(delivery.litres for delivery in deliveries),
        total=total,
        per_flat=None if total is None else total / flats,
        if_all_board=sum(board.of(delivery.litres) for delivery in deliveries),
        if_all_private=sum(private.of(delivery.litres) for delivery in deliveries) if private else None,
    )


def month_of(time):
    day = time.astimezone(INDIA)
    return day.year, day.month
