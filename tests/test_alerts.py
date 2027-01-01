"""Tests for when to send an alert (SPEC.md, W6)."""

import pytest

from app.alerts import LastAlert, is_settled, needs_alert
from app.forecast import make_forecast
from tests.histories import DEMO_SUMP, SMALL_SUMP, after, arrived, booked, finished, level, steady_history, tap


def history(feet, *later):
    return steady_history(DEMO_SUMP, DEMO_SUMP.litres(feet), 12_000, delay=30) + list(later)


def alert_at(hours, events, last=None, sump=DEMO_SUMP):
    events = [event for event in events if event.time <= after(hours)]
    return needs_alert(make_forecast(events, sump, after(hours)), events, last, sump)


def test_w6_an_alert_from_3_hours_before_the_book_by_time():
    # At 6 feet the book-by time is 28.5 hours away
    assert not alert_at(25.4, history(6))
    assert alert_at(25.5, history(6))


def test_w6_only_one_alert():
    last = LastAlert(after(26), litres=27_000)
    assert not alert_at(27, history(6), last)
    assert not alert_at(40, history(6), last)


@pytest.mark.parametrize("feet", [3, 4.15])  # 4.15 is a little more than expected, but less than the last reading
def test_w6_a_lower_level_does_not_bring_the_next_alert(feet):
    last = LastAlert(after(26), litres=DEMO_SUMP.litres(6))
    assert not alert_at(31, history(6, level(27, feet)), last)


def test_w6_the_next_alert_comes_after_a_higher_level():
    last = LastAlert(after(26), litres=27_000)
    events = history(6, arrived(30, 10_000), level(31, 5))
    assert not alert_at(32, events, last)  # enough water for now
    assert alert_at(45, events, last)


def test_w6_the_next_alert_comes_after_a_booking():
    last = LastAlert(after(26), litres=27_000)
    events = history(6, booked(27), arrived(36, 5_000))
    assert not alert_at(28, events, last)  # the tanker is on its way
    assert alert_at(38, events, last)


def test_no_alert_while_a_tanker_is_booked():
    assert not alert_at(30, history(6, booked(10)))


def test_w6_one_alert_when_a_booked_tanker_is_12_hours_late():
    events = history(6, booked(1), level(20, 4))  # expected at hour 31
    assert not alert_at(42, events)
    assert alert_at(43, events)
    assert not alert_at(44, events, LastAlert(after(43), litres=DEMO_SUMP.litres(4)))


def test_w6_an_alert_is_settled_by_a_booking_or_enough_water():
    def settled(hours, events):
        return is_settled(make_forecast(events, DEMO_SUMP, after(hours)))

    assert settled(1, history(6))  # the book-by time is far away again
    assert settled(30, history(6, booked(29)))
    assert not settled(26, history(6))
    assert not settled(45, history(6, booked(1), level(20, 4)))  # the tanker is late
    assert not settled(30, history(6, tap(29)))  # nobody knows


def test_w6_after_it_is_settled_the_next_alert_can_come():
    assert alert_at(26, history(6), LastAlert(after(-50), litres=54_000, settled=True))


def test_water_finished_is_an_alert_too():
    assert alert_at(2, history(6, finished(1)))
    assert alert_at(2, [finished(1)], sump=SMALL_SUMP)  # also without enough data for a forecast


def test_no_alert_when_the_level_is_unknown_or_there_is_not_enough_data():
    assert not alert_at(30, history(6, tap(29)))
    assert not alert_at(49, history(6))
    assert not alert_at(1, [level(0, 1)], sump=SMALL_SUMP)
