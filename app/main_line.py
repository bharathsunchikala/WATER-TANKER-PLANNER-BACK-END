"""Picks the one line that the screen shows (SPEC.md, section 5)."""

from dataclasses import dataclass

from app.texts import say, say_decimal, say_range, say_time


@dataclass(frozen=True)
class MainLine:
    code: str  # which row of the table is true
    text: str  # the big line
    details: list[str]  # the smaller lines below it


def main_line(forecast, language="en"):
    """The first row of the table that is true."""
    if forecast.ask_level:
        return MainLine("new_level", say(language, "new_level"), [why_a_new_level(forecast, language)])
    if forecast.finished:
        details = booking_details(forecast, language) + small_sump_details(forecast, language)
        return MainLine("finished", finished_text(forecast, language), details)
    if forecast.booking:
        details = booking_details(forecast, language) + run_out_details(forecast, language)
        details += small_sump_details(forecast, language)
        return MainLine("booked", expected_text("booked", forecast, language), details)
    if not forecast.run_out:
        return MainLine("not_enough", say(language, "not_enough"), missing_details(forecast, language))
    details = run_out_details(forecast, language) + why_this_time(forecast, language)
    if forecast.run_out.book_now:
        return MainLine("book_now", say(language, "book_now"), details)
    time = say_time(language, forecast.run_out.book_by, forecast.now)
    return MainLine("book_by", say(language, "book_by", time=time), details)


def why_a_new_level(forecast, language):
    if forecast.ask_level == "old":
        return say(language, "why_old", time=say_time(language, forecast.last_reading.time, forecast.now))
    return say(language, "why_tap")


def finished_text(forecast, language):
    if not forecast.booking:
        return say(language, "finished")
    return expected_text("finished_booked", forecast, language)


def expected_text(key, forecast, language):
    """F13: when the tanker is expected, or was expected."""
    expected = forecast.booking.expected
    if expected <= forecast.now:
        key += "_past"
    return say(language, key, time=say_time(language, expected, forecast.now))


def booking_details(forecast, language):
    """F13: is the tanker late, and may the water finish first?"""
    details = []
    if forecast.booking and forecast.booking.late:
        details.append(say(language, "late"))
    if forecast.may_finish_first and not forecast.finished:
        details.append(say(language, "may_finish_first"))
    return details


def missing_details(forecast, language):
    """F7: what is missing for a first forecast."""
    details = []
    if forecast.readings_missing:
        details.append(say(language, "readings_missing", count=forecast.readings_missing))
    if forecast.days_missing:
        details.append(say(language, "days_missing", count=forecast.days_missing))
    return details


def run_out_details(forecast, language):
    """F9 and F12: when the water finishes, without and with tap water."""
    run_out = forecast.run_out
    if not run_out:
        return []
    if run_out.hours_left == 0:
        return [say(language, "pump_stops")]
    details = [say(language, "runs_out", range=say_range(language, run_out.earliest, run_out.latest, forecast.now))]
    if run_out.tap_covers_use:
        details.append(say(language, "tap_covers"))
    elif run_out.days_with_tap and run_out.days_with_tap > 30:
        details.append(say(language, "tap_month"))
    elif run_out.days_with_tap and run_out.days_with_tap >= 0.1:
        details.append(say(language, "tap_days", days=say_decimal(run_out.days_with_tap, places=1)))
    return details


def why_this_time(forecast, language):
    """F11: why we ask to book this early."""
    return small_sump_details(forecast, language) or [say(language, "delay", hours=round(forecast.delay_hours))]


def small_sump_details(forecast, language):
    """F14 and D2: needed whenever the "book by" mark is at the top."""
    run_out = forecast.run_out
    if not run_out or not run_out.small_sump:
        return []
    return [say(language, "small_sump", full=round(run_out.full_sump_hours), hours=round(forecast.delay_hours))]
