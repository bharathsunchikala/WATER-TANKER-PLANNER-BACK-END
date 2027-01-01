"""Compares old forecasts with what really happened (SPEC.md, section 8).

A forecast is a straight line: the level at one moment, going down by the same use every day.
So the level and the use are enough to know what it said for any later time.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.forecast import (
    INDIA,
    ROUNDING,
    Reading,
    find_gaps,
    in_time_order,
    make_forecast,
    measured_tap,
    recent_days,
    tankers_fitted,
    to_reading,
    use_by_day,
    water_left,
)

CLOSE_ENOUGH = timedelta(hours=3)  # A4
ENOUGH_TO_JUDGE = 10  # A7


@dataclass(frozen=True)
class SavedForecast:
    """A2: made when a real reading was saved, and never changed."""

    time: datetime
    litres: float
    typical_use: float  # a day
    last_day_use: float  # A3: the baseline


@dataclass(frozen=True)
class Accuracy:
    """A6: how good the forecasts were, 24 or 48 hours later."""

    hours: int
    count: int
    left_out: int  # A5
    planner_error: float | None = None  # the average, in litres
    baseline_error: float | None = None
    planner_share: float | None = None  # as a part of the full sump
    baseline_share: float | None = None
    planner_closer: int = 0

    @property
    def verdict(self):
        """A7: be honest."""
        if self.count < ENOUGH_TO_JUDGE:
            return "too_early"
        if abs(self.planner_error - self.baseline_error) < ROUNDING:
            return "draw"
        return "planner_better" if self.planner_error < self.baseline_error else "baseline_better"


def forecast_to_save(events, sump, now):
    """A2 and A3: the forecast at this moment, or None when there is not enough data."""
    forecast = make_forecast(events, sump, now)
    if not forecast.run_out:
        return None
    known = in_time_order(event for event in events if event.time <= now)
    days = recent_days(use_by_day(find_gaps(known, sump), sump), now.astimezone(INDIA).date())
    # The real water, also when it is below where the pump stops
    litres = min(forecast.last_reading.litres, sump.full_litres) if forecast.last_reading.time == now else forecast.litres
    return SavedForecast(now, litres, forecast.use.typical, last_day_use=days[-1])


def replay(events, sump):
    """A8: the forecasts that the app would have made at each reading. Each one knows only what came before."""
    times = [event.time for event in in_time_order(events) if to_reading(event, sump)]
    forecasts = [forecast_to_save(events, sump, time) for time in times]
    return [forecast for forecast in forecasts if forecast]


def compare(forecasts, events, sump, hours):
    """A4 to A6: every forecast against the real reading 24 or 48 hours later."""
    gaps = find_gaps(in_time_order(events), sump)
    errors, left_out = [], 0
    for forecast in forecasts:
        real = closest_reading(gaps, forecast.time + timedelta(hours=hours))
        if not real:
            continue
        between = [gap for gap in gaps if gap.start.time >= forecast.time and gap.end.time <= real.time]
        if any(has_unknown_water(gap, sump) for gap in between):
            left_out += 1
            continue
        planner = predict(forecast.litres, forecast.typical_use, between, sump)
        baseline = predict(forecast.litres, forecast.last_day_use, between, sump)
        errors.append((abs(planner - real.litres), abs(baseline - real.litres)))
    if not errors:
        return Accuracy(hours, 0, left_out)
    planner_error, baseline_error = (sum(column) / len(errors) for column in zip(*errors))
    return Accuracy(
        hours=hours,
        count=len(errors),
        left_out=left_out,
        planner_error=planner_error,
        baseline_error=baseline_error,
        planner_share=planner_error / sump.full_litres,
        baseline_share=baseline_error / sump.full_litres,
        planner_closer=sum(baseline - planner > ROUNDING for planner, baseline in errors),
    )


def closest_reading(gaps, target):
    """A4: the reading closest to this time, if it is within 3 hours."""
    readings = [gap.end for gap in gaps if abs(gap.end.time - target) <= CLOSE_ENOUGH]
    return min(readings, key=lambda reading: abs(reading.time - target), default=None)


def has_unknown_water(gap, sump):
    """A5: did water come that nobody measured?"""
    if gap.tap_came:
        return measured_tap(gap) is None
    return gap.used_litres < -ROUNDING or not tankers_fitted(gap, sump)


def predict(litres, use_per_day, gaps, sump):
    """A4 and A5: follow the straight line from reading to reading, and add the water that we know about."""
    for gap in gaps:
        if gap.tap_came:
            # The measured difference already contains the use during these few hours
            litres = min(litres + gap.end.litres - gap.start.litres, sump.full_litres)
        else:
            litres = water_left(Reading(gap.start.time, litres), gap.tankers, sump, use_per_day, gap.end.time)
    return litres
