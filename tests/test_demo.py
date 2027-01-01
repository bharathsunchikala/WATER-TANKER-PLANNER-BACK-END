"""Tests for the demo building (SPEC.md, section 2 and T4)."""

from datetime import timedelta

import pytest

from app.demo import DEMO_SUMP, demo_events
from app.forecast import Event, find_gaps, make_forecast, tankers_fitted
from app.main_line import main_line
from tests.histories import after
from tools.evaluate import evaluate

# The demo must work whenever someone opens the page, so try it every 10 minutes for 2 days
ALL_DAY = [after(minutes / 60) for minutes in range(0, 2 * 24 * 60, 10)]

A_MINUTE = timedelta(minutes=1)


def test_synthetic_evaluation_matches_the_documented_example():
    assert [(r.hours, r.count, round(r.planner_error), round(r.baseline_error)) for r in evaluate()] == [
        (24, 25, 450, 894),
        (48, 23, 458, 1322),
    ]


def forecast_after(now, *messages):
    """The demo building after these extra messages, one minute apart."""
    events, moment = demo_events(now), now
    for kind, amounts in messages:
        moment += A_MINUTE
        events.append(Event(kind, moment, **amounts))
    return make_forecast(events, DEMO_SUMP, moment)


def test_the_sump_holds_54368_litres():
    assert round(DEMO_SUMP.full_litres) == 54_368


@pytest.mark.parametrize("now", ALL_DAY[::36])
def test_the_history_covers_the_last_14_days_and_ends_now(now):
    times = [event.time for event in demo_events(now)]
    assert max(times) == now
    assert timedelta(days=13) < now - min(times) <= timedelta(days=14)


def test_daily_use_is_12000_litres_at_any_time_of_day():
    for now in ALL_DAY:
        assert forecast_after(now).use.typical == pytest.approx(12_000), now


def test_the_delay_is_30_hours_from_6_deliveries():
    for now in ALL_DAY:
        forecast = forecast_after(now)
        assert (forecast.delay_hours, forecast.deliveries) == (pytest.approx(30), 6), now
        assert forecast.booking is None, now


def test_t4_the_demo_starts_at_6_feet():
    for now in ALL_DAY:
        run_out = forecast_after(now).run_out
        assert (round(run_out.hours_left, 1), round(run_out.hours_to_book, 1)) == (70.7, 28.7), now


def test_t4_a_message_of_4_feet():
    for now in ALL_DAY:
        run_out = forecast_after(now, ("level", {"feet": 4})).run_out
        assert (round(run_out.hours_left, 1), round(run_out.hours_to_book, 1)) == (43.5, 1.5), now


def test_t4_then_a_tanker_of_10000_litres():
    for now in ALL_DAY:
        run_out = forecast_after(now, ("level", {"feet": 4}), ("arrived", {"litres": 10_000})).run_out
        assert (round(run_out.hours_left, 1), round(run_out.hours_to_book, 1)) == (63.5, 21.5), now


def test_t4_water_finished_gives_book_now():
    for now in ALL_DAY:
        assert main_line(forecast_after(now, ("finished", {}))).text == "Water finished. Book now", now


def test_tap_water_comes_on_some_days_and_is_measured():
    for now in ALL_DAY:
        run_out = forecast_after(now).run_out
        assert run_out.days_with_tap is not None and 3 < run_out.days_with_tap < 14, now


def test_the_water_always_stays_inside_the_sump():
    for now in ALL_DAY:
        for event in demo_events(now):
            if event.kind == "level":
                litres = DEMO_SUMP.litres(event.feet)
                assert DEMO_SUMP.pump_limit_litres < litres <= DEMO_SUMP.full_litres, (now, event)


def test_every_demo_tanker_fits():
    for now in ALL_DAY:
        assert all(tankers_fitted(gap, DEMO_SUMP) for gap in find_gaps(sorted(demo_events(now), key=lambda e: e.time), DEMO_SUMP)), now
