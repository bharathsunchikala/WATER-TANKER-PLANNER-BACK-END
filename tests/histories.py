"""Small building blocks for the tests: sumps, messages and whole histories."""

from datetime import datetime, timedelta

from app.forecast import INDIA, Event, Sump, box_litres

DEMO_SUMP = Sump(full_litres=box_litres(20, 12, 8), full_depth_ft=8)
SMALL_SUMP = Sump(full_litres=10_000, full_depth_ft=6)
BIG_SUMP = Sump(full_litres=200_000, full_depth_ft=10)  # room for many days without a tanker

MIDNIGHT = datetime(2026, 12, 14, tzinfo=INDIA)


def after(hours):
    """A time this many hours after midnight on 14 December."""
    return MIDNIGHT + timedelta(hours=hours)


def level(hours, feet):
    return Event("level", after(hours), feet=feet)


def big_level(hours, litres):
    return level(hours, BIG_SUMP.feet(litres))


def finished(hours):
    return Event("finished", after(hours))


def tap(hours):
    return Event("tap", after(hours))


def booked(hours):
    return Event("booked", after(hours))


def arrived(hours, litres):
    return Event("arrived", after(hours), litres=litres)


# Whole histories. They all end at midnight on 14 December, which is after(0).


def steady_history(sump, litres, use_per_day, delay=None):
    """The same level every midnight for 5 days, because a tanker replaces what was used."""
    events = []
    for hours in range(-120, 1, 24):
        if delay:
            events.append(booked(hours - delay))
        events.append(arrived(hours, use_per_day))
        events.append(level(hours, sump.feet(litres)))
    return events


def changing_history(uses, litres_now):
    """One reading every midnight, with a different use on each day."""
    hours, litres = -24 * len(uses), litres_now + sum(uses)
    events = [big_level(hours, litres)]
    for use in uses:
        hours, litres = hours + 24, litres - use
        events.append(big_level(hours, litres))
    return events


def history_with_tap(tap_days, tap_litres):
    """500 litres used every hour for 7 days. On the last few days, tap water comes at 6:30 am."""
    litres, events = 100_000, [big_level(0, 100_000)]
    for days_ago in range(1, 8):
        midnight = -24 * days_ago
        if days_ago <= tap_days:
            at_8_am = litres + 16 * 500
            at_6_am = at_8_am + 2 * 500 - tap_litres
            events += [big_level(midnight + 6, at_6_am), tap(midnight + 6.5), big_level(midnight + 8, at_8_am)]
            litres = at_6_am + 6 * 500
        else:
            litres += 24 * 500
        events.append(big_level(midnight, litres))
    return events
