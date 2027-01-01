"""The forecast: when will the water finish, and by when must we book a tanker?

Plain functions, with no web or database code. The rule numbers (F1, F2 and so on)
are explained in SPEC.md, section 4.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from statistics import quantiles

# India has no summer time, so a fixed difference from UTC is enough.
INDIA = timezone(timedelta(hours=5, minutes=30), "IST")

LITRES_PER_CUBIC_FOOT = 28.3168
ROUNDING = 1  # litre: decimals are never exact, so less than this means nothing

ONE_DAY = timedelta(days=1)
GOOD_TIME_NEEDED = timedelta(hours=18)  # F5: a day counts from this much good time
DAYS_TO_USE = 7  # F6
OLDEST_DAY = 14  # F6: in days
READINGS_NEEDED = 5  # F7
DAYS_NEEDED = 3  # F7
OLD_READING = timedelta(hours=48)  # F8
FIRST_DELAY_HOURS = 48  # F10: used until there are enough deliveries
DELIVERIES_NEEDED = 5  # F10
DELIVERIES_TO_USE = 10  # F10
BOOKING_EXPIRES = timedelta(days=7)  # F10
SAFETY_HOURS = 12  # F11
HALF_HOUR = timedelta(minutes=30)
LAST_WEEK = timedelta(days=7)  # F12
TAP_SUPPLIES_NEEDED = 3  # F12
LONGEST_TAP_GAP = timedelta(hours=4)  # M6
LATE_AFTER = timedelta(hours=12)  # F13


def box_litres(length_ft, width_ft, depth_ft):
    """F1: the litres in a box-shaped tank, from its size in feet."""
    return length_ft * width_ft * depth_ft * LITRES_PER_CUBIC_FOOT


@dataclass(frozen=True)
class Sump:
    """The underground water tank of one building."""

    full_litres: float
    full_depth_ft: float
    pump_limit_share: float = 0.10  # F2: the pump can't reach this part at the bottom

    @property
    def pump_limit_litres(self):
        return self.full_litres * self.pump_limit_share

    def litres(self, feet):
        """F1: from water depth to litres."""
        return feet * self.full_litres / self.full_depth_ft

    def feet(self, litres):
        return litres * self.full_depth_ft / self.full_litres

    def usable(self, litres):
        """F2: the water that the pump can still reach."""
        return max(litres - self.pump_limit_litres, 0)


@dataclass(frozen=True)
class Event:
    """One confirmed message about the water."""

    kind: str  # "level", "finished", "booked", "arrived" or "tap"
    time: datetime
    feet: float | None = None  # only for "level"
    litres: float | None = None  # only for "arrived"
    private: bool = False  # only for "arrived": not from the water board (C4)


@dataclass(frozen=True)
class Reading:
    """A known amount of water, from a "level" or a "finished" message."""

    time: datetime
    litres: float
    finished: bool = False


@dataclass(frozen=True)
class Gap:
    """The time between two readings in a row, and the water that came in it."""

    start: Reading
    end: Reading
    tankers: list[Event]
    tap_came: bool

    @property
    def length(self):
        return self.end.time - self.start.time

    @property
    def used_litres(self):
        """F3: what we had, plus what came, minus what is left."""
        return self.start.litres + sum(t.litres for t in self.tankers) - self.end.litres


@dataclass(frozen=True)
class DailyUse:
    """F6: litres a day."""

    low: float
    typical: float
    high: float


def to_reading(event, sump):
    """The reading in this message, or None for the other kinds of message."""
    if event.kind == "level":
        return Reading(event.time, sump.litres(event.feet))
    if event.kind == "finished":
        return Reading(event.time, sump.pump_limit_litres, finished=True)
    return None


def find_gaps(events, sump):
    """Cut the history at each reading. The events must be in time order."""
    gaps = []
    start, tankers, tap_came = None, [], False
    for event in events:
        reading = to_reading(event, sump)
        if event.kind == "arrived":
            tankers.append(event)
        elif event.kind == "tap":
            tap_came = True
        elif reading:
            if start:
                gaps.append(Gap(start, reading, tankers, tap_came))
            start, tankers, tap_came = reading, [], False
    return gaps


def is_good_gap(gap, sump):
    """F4: can we trust the water use in this gap?"""
    return (
        gap.length > timedelta(0)
        and not gap.tap_came
        and not gap.end.finished
        and gap.used_litres > -ROUNDING
        and tankers_fitted(gap, sump)
    )


def tankers_fitted(gap, sump):
    """F4: was there room for each tanker, with steady use until it came?"""
    litres = gap.start.litres
    for tanker in gap.tankers:
        litres += tanker.litres
        used_so_far = gap.used_litres * ((tanker.time - gap.start.time) / gap.length)
        if litres - used_so_far > sump.full_litres + ROUNDING:
            return False
    return True


def split_by_day(start, end):
    """Cut a stretch of time at each midnight in India, into (day, how long) pairs."""
    while start < end:
        day = start.astimezone(INDIA).date()
        midnight = datetime.combine(day + ONE_DAY, time(), INDIA)
        stop = min(end, midnight)
        yield day, stop - start
        start = stop


def use_by_day(gaps, sump):
    """F5: the litres used on each day that counts, as {day: litres}."""
    litres = defaultdict(float)
    good_time = defaultdict(timedelta)
    for gap in gaps:
        if is_good_gap(gap, sump):
            for day, part in split_by_day(gap.start.time, gap.end.time):
                litres[day] += gap.used_litres * (part / gap.length)
                good_time[day] += part
    return {
        day: litres[day] * (ONE_DAY / good_time[day])
        for day in good_time
        if good_time[day] >= GOOD_TIME_NEEDED and litres[day] >= ROUNDING
    }


def recent_days(by_day, today):
    """F6: the use on the last 7 days that count, none older than 14 days."""
    days = [day for day in sorted(by_day) if (today - day).days <= OLDEST_DAY]
    return [by_day[day] for day in days[-DAYS_TO_USE:]]


def daily_use(days):
    """F6: the median day, with the lower and upper quartile around it."""
    low, typical, high = quantiles(days, n=4, method="inclusive")
    return DailyUse(low, typical, high)


@dataclass(frozen=True)
class Booking:
    """F13: a tanker that is on the way."""

    expected: datetime
    late: bool


@dataclass(frozen=True)
class RunOut:
    """When the water finishes, and by when to book."""

    hours_left: float  # at typical use
    earliest: datetime  # F9: from here
    latest: datetime  # F9: to here
    hours_to_book: float  # F11: below 0 when it is too late
    book_by: datetime
    book_now: bool
    book_by_litres: float  # D2: the "book by" mark in the drawing
    full_sump_hours: float  # F14: how long a full sump lasts
    small_sump: bool
    tap_covers_use: bool  # F12
    days_with_tap: float | None


@dataclass(frozen=True)
class Forecast:
    """All the answers at one moment. None means "we can't know this now"."""

    now: datetime
    last_reading: Reading | None
    ask_level: str | None  # F8: "old" or "tap" when we need a new level
    finished: bool  # "water finished" was the last news
    readings_missing: int  # F7
    days_missing: int
    delay_hours: float  # F10
    deliveries: int
    booking: Booking | None
    may_finish_first: bool  # F13
    litres: float | None  # F8: the level now
    use: DailyUse | None
    run_out: RunOut | None


def why_ask_level(last, since_last, now):
    """F8: the reason we need a new level, or None."""
    if last and now - last.time > OLD_READING:
        return "old"
    if any(event.kind == "tap" for event in since_last):
        return "tap"
    return None


def level_now(last, tankers, sump, use_per_day, now):
    """F8: the water that is left, never shown below where the pump stops."""
    return max(water_left(last, tankers, sump, use_per_day, now), sump.pump_limit_litres)


def water_left(last, tankers, sump, use_per_day, now):
    """F8: the last reading, minus the use since then, plus the tankers since then."""
    litres, moment = min(last.litres, sump.full_litres), last.time
    for tanker in tankers:
        litres = after_use(litres, use_per_day, tanker.time - moment, sump) + tanker.litres
        litres = min(litres, sump.full_litres)
        moment = tanker.time
    return after_use(litres, use_per_day, now - moment, sump)


def after_use(litres, use_per_day, how_long, sump):
    """The pump can't use water below its limit, so a lower level stays as it is."""
    lowest = min(litres, sump.pump_limit_litres)
    return max(litres - use_per_day * (how_long / ONE_DAY), lowest)


def match_deliveries(events):
    """F10: give each arrival the oldest open booking. Returns the delays in hours, and what is still open."""
    delays, waiting = [], []
    for event in events:
        if event.kind == "booked":
            waiting.append(event.time)
        elif event.kind == "arrived":
            waiting = still_open(waiting, event.time)
            if waiting:
                delays.append((event.time - waiting.pop(0)) / timedelta(hours=1))
    return delays, waiting


def still_open(bookings, now):
    return [booked for booked in bookings if now - booked <= BOOKING_EXPIRES]


def delivery_delay(delays):
    """F10: the hours within which 3 out of 4 tankers came."""
    if len(delays) < DELIVERIES_NEEDED:
        return FIRST_DELAY_HOURS
    return quantiles(delays[-DELIVERIES_TO_USE:], n=4, method="inclusive")[2]


def tanker_on_the_way(bookings, delay_hours, now):
    """F13: the oldest open booking, or None."""
    bookings = still_open(bookings, now)
    if not bookings:
        return None
    expected = bookings[0] + timedelta(hours=delay_hours)
    return Booking(round_down(expected), late=now >= expected + LATE_AFTER)


def water_may_finish_first(booking, run_out, now):
    """F13: an overdue tanker may still need another 12 hours."""
    if not booking or not run_out:
        return False
    tanker_comes = booking.expected if booking.expected > now else now + LATE_AFTER
    return run_out.earliest < tanker_comes


def round_down(moment):
    """F11: down to the half hour, in India time."""
    moment = moment.astimezone(INDIA) + timedelta(seconds=1)  # decimals can end just under the half hour
    return moment.replace(minute=moment.minute // 30 * 30, second=0, microsecond=0)


def measured_tap(gap):
    """M6: the litres of tap water in this gap, or None when we can't tell."""
    if not gap.tap_came or gap.length > LONGEST_TAP_GAP:
        return None
    return max(-gap.used_litres, 0) or None


def usual_tap(gaps, now):
    """F12: tap water a day over the last 7 days, or None with too few measured supplies."""
    recent = [gap for gap in gaps if now - gap.end.time <= LAST_WEEK]
    supplies = [litres for gap in recent if (litres := measured_tap(gap))]
    if len(supplies) < TAP_SUPPLIES_NEEDED:
        return None
    return sum(supplies) / 7


def find_run_out(litres, sump, use, delay_hours, tap_per_day, now):
    """F9, F11, F12 and F14: from the level now to the book-by time."""
    usable = sump.usable(litres)
    hours_left = usable / use.typical * 24
    hours_needed = delay_hours + SAFETY_HOURS
    book_by = round_down(now + timedelta(hours=hours_left - hours_needed))
    earliest = round_down(now + timedelta(days=usable / use.high))
    latest = round_down(now + timedelta(days=usable / use.low))
    book_by_litres = sump.pump_limit_litres + use.typical * hours_needed / 24
    full_sump_hours = sump.usable(sump.full_litres) / use.typical * 24
    tap_covers_use = tap_per_day is not None and tap_per_day >= use.typical
    return RunOut(
        hours_left=hours_left,
        earliest=earliest,
        latest=max(latest, earliest + HALF_HOUR),
        hours_to_book=hours_left - hours_needed,
        book_by=book_by,
        book_now=book_by <= now,
        book_by_litres=min(book_by_litres, sump.full_litres),
        full_sump_hours=full_sump_hours,
        small_sump=full_sump_hours <= hours_needed,
        tap_covers_use=tap_covers_use,
        days_with_tap=None if tap_per_day is None or tap_covers_use else usable / (use.typical - tap_per_day),
    )


def in_time_order(events):
    """At the same time, a reading comes last, because it already includes the new water."""
    return sorted(events, key=lambda event: (event.time, event.kind in ("level", "finished")))


def make_forecast(events, sump, now):
    """All the answers at one moment. Messages from after that moment are ignored."""
    events = in_time_order(event for event in events if event.time <= now)
    readings = [reading for event in events if (reading := to_reading(event, sump))]
    gaps = find_gaps(events, sump)
    days = recent_days(use_by_day(gaps, sump), now.astimezone(INDIA).date())
    enough = len(readings) >= READINGS_NEEDED and len(days) >= DAYS_NEEDED
    use = daily_use(days) if enough else None

    delays, bookings = match_deliveries(events)
    delay_hours = delivery_delay(delays)
    booking = tanker_on_the_way(bookings, delay_hours, now)

    last = readings[-1] if readings else None
    since_last = [event for event in events if last and event.time > last.time]
    tankers = [event for event in since_last if event.kind == "arrived"]
    ask_level = why_ask_level(last, since_last, now)
    litres = run_out = None
    if last and not ask_level:
        litres = level_now(last, tankers, sump, use.typical if use else 0, now)
        if use:
            run_out = find_run_out(litres, sump, use, delay_hours, usual_tap(gaps, now), now)

    return Forecast(
        now=now,
        last_reading=last,
        ask_level=ask_level,
        finished=bool(last and last.finished and not tankers),
        readings_missing=max(READINGS_NEEDED - len(readings), 0),
        days_missing=max(DAYS_NEEDED - len(days), 0),
        delay_hours=delay_hours,
        deliveries=len(delays),
        booking=booking,
        may_finish_first=water_may_finish_first(booking, run_out, now),
        litres=litres,
        use=use,
        run_out=run_out,
    )
