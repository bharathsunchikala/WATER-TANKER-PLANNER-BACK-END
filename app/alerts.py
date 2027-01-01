"""Decides when the committee gets an alert (SPEC.md, W6)."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.forecast import ROUNDING, to_reading

ALERT_BEFORE = timedelta(hours=3)
ENOUGH_TIME = timedelta(hours=6)  # more than ALERT_BEFORE, so that small changes don't bring a second alert


@dataclass(frozen=True)
class LastAlert:
    time: datetime
    litres: float  # the last reading at that time
    settled: bool = False  # there was a booking or enough water after it


def needs_alert(forecast, events, last_alert, sump):
    """W6: it is urgent, and the committee does not know it yet."""
    if not is_urgent(forecast):
        return False
    return last_alert is None or last_alert.settled or something_changed(events, last_alert, sump)


def is_urgent(forecast):
    """The book-by time is 3 hours away or closer, or a booked tanker is 12 hours late."""
    if forecast.ask_level:
        return False
    if forecast.booking:
        return forecast.booking.late
    run_out = forecast.run_out
    return forecast.finished or bool(run_out and run_out.book_by - forecast.now <= ALERT_BEFORE)


def is_settled(forecast):
    """The reason for the last alert is gone: a tanker is on its way, or there is enough water."""
    if forecast.ask_level:
        return False
    if forecast.booking:
        return not forecast.booking.late
    run_out = forecast.run_out
    return bool(run_out and run_out.book_by - forecast.now > ENOUGH_TIME)


def something_changed(events, last_alert, sump):
    """W6: since the last alert a tanker came, or a reading was higher than the one before the alert."""
    for event in events:
        if event.time <= last_alert.time:
            continue
        reading = to_reading(event, sump)
        if event.kind == "arrived" or (reading and reading.litres > last_alert.litres + ROUNDING):
            return True
    return False
