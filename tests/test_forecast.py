"""Tests for the forecast. Each test name starts with the rule it checks (SPEC.md, section 4)."""

from datetime import date, timedelta

import pytest

from app.forecast import (
    DailyUse,
    Sump,
    box_litres,
    daily_use,
    find_gaps,
    in_time_order,
    is_good_gap,
    make_forecast,
    recent_days,
    round_down,
    use_by_day,
)
from tests.histories import (
    BIG_SUMP,
    DEMO_SUMP,
    SMALL_SUMP,
    after,
    arrived,
    big_level,
    booked,
    changing_history,
    finished,
    history_with_tap,
    level,
    steady_history,
    tap,
)

# F1: litres


def test_f1_litres_from_length_width_and_water_depth():
    assert round(box_litres(10, 10, 4)) == 11_327


def test_f1_a_full_demo_sump_holds_54368_litres():
    assert round(DEMO_SUMP.litres(8)) == 54_368


def test_f1_litres_per_foot_when_only_the_capacity_is_known():
    assert round(SMALL_SUMP.litres(1)) == 1_667


def test_f1_feet_and_litres_turn_into_each_other():
    assert SMALL_SUMP.feet(SMALL_SUMP.litres(4.5)) == pytest.approx(4.5)


# F2: usable water


def test_f2_the_pump_cannot_reach_the_bottom_ten_percent():
    assert SMALL_SUMP.usable(10_000) == 9_000


def test_f2_the_ten_percent_can_be_changed():
    sump = Sump(full_litres=10_000, full_depth_ft=6, pump_limit_share=0.2)
    assert sump.usable(10_000) == 8_000


def test_f2_usable_water_is_never_below_zero():
    assert SMALL_SUMP.usable(500) == 0


# F3: water used between two readings


def test_f3_used_is_start_plus_tankers_minus_end():
    [gap] = find_gaps([level(0, 3), arrived(6, 5_000), level(12, 4)], SMALL_SUMP)
    assert gap.used_litres == pytest.approx(5_000 + 5_000 - 6_667, abs=1)


def test_f3_a_tanker_at_the_time_of_a_reading_is_part_of_that_reading():
    first, second = find_gaps([level(0, 3), arrived(12, 5_000), level(12, 5), level(20, 4)], SMALL_SUMP)
    assert (len(first.tankers), len(second.tankers)) == (1, 0)


# F4: gaps we can't trust


def only_gap(*events, sump=SMALL_SUMP):
    [gap] = find_gaps(events, sump)
    return gap


def test_f4_a_plain_gap_is_good():
    assert is_good_gap(only_gap(level(0, 5), level(12, 4)), SMALL_SUMP)


def test_f4_skip_a_gap_with_tap_water():
    assert not is_good_gap(only_gap(level(0, 5), tap(6), level(12, 4)), SMALL_SUMP)


def test_f4_skip_a_gap_that_ends_with_water_finished():
    assert not is_good_gap(only_gap(level(0, 5), finished(12)), SMALL_SUMP)


def test_f4_a_gap_that_starts_with_water_finished_is_good():
    assert is_good_gap(only_gap(finished(0), arrived(1, 5_000), level(12, 2)), SMALL_SUMP)


def test_f4_skip_a_gap_where_the_level_rose_for_no_known_reason():
    assert not is_good_gap(only_gap(level(0, 3), level(12, 4)), SMALL_SUMP)


def test_f4_skip_a_gap_when_the_tanker_could_not_have_fitted():
    # 3 feet is 5,000 litres, so a 10,000 litre tanker does not fit in a 10,000 litre sump
    assert not is_good_gap(only_gap(level(0, 3), arrived(1, 10_000), level(12, 5)), SMALL_SUMP)


def test_f4_a_tanker_fits_once_enough_water_was_used():
    # 5.4 feet is 9,000 litres. By hour 20, about 5,500 litres are gone, so 5,000 more fit.
    assert is_good_gap(only_gap(level(0, 5.4), arrived(20, 5_000), level(24, 4.4)), SMALL_SUMP)


def test_f4_a_tiny_decimal_error_does_not_lose_a_gap_with_no_use():
    # 1.3 feet plus 5,000 litres is exactly 4.3 feet, but decimals give a little less than 0
    assert is_good_gap(only_gap(level(0, 1.3), arrived(1, 5_000), level(12, 4.3)), SMALL_SUMP)


def test_f4_skip_two_readings_at_the_same_time():
    assert not is_good_gap(only_gap(level(0, 5), level(0, 4)), SMALL_SUMP)


# F5: work in whole days


def use_of(*events):
    return use_by_day(find_gaps(events, BIG_SUMP), BIG_SUMP)


def test_f5_daily_use_is_right_when_people_use_more_by_day():
    """12,000 litres a day, 70% of it between 8 am and 8 pm. Not 16,800 and not 7,200."""
    litres, events = 180_000, []
    for day in range(8):
        events.append(big_level(day * 24 + 8, litres))
        events.append(big_level(day * 24 + 20, litres - 8_400))
        litres -= 12_000
    assert daily_use(list(use_of(*events).values())).typical == pytest.approx(12_000)


def test_f5_the_first_day_needs_18_good_hours_too():
    days = use_of(big_level(8, 100_000), big_level(48, 80_000))
    assert list(days) == [date(2026, 12, 15)]


def test_f5_a_day_with_exactly_18_good_hours_counts():
    assert use_of(big_level(0, 100_000), big_level(18, 91_000)) == {date(2026, 12, 14): pytest.approx(12_000)}


def test_f5_a_day_with_less_than_18_good_hours_does_not_count():
    assert use_of(big_level(0, 100_000), big_level(17.9, 91_000)) == {}


def test_f5_a_day_with_no_water_use_does_not_count():
    assert use_of(big_level(0, 100_000), big_level(24, 100_000)) == {}


def test_f5_days_start_at_midnight_in_india_not_in_london():
    # 12,000 litres on 14 December and 24,000 on 15 December, with one reading at each midnight
    days = use_of(big_level(0, 100_000), big_level(24, 88_000), big_level(48, 64_000))
    assert days == {date(2026, 12, 14): pytest.approx(12_000), date(2026, 12, 15): pytest.approx(24_000)}


# F6: typical, low and high use


def test_f6_typical_is_the_median_and_low_and_high_are_the_quartiles():
    days = [22_000, 10_000, 14_000, 16_000, 20_000, 12_000, 18_000]
    assert daily_use(days) == DailyUse(low=13_000, typical=16_000, high=19_000)


def test_f6_use_only_the_last_7_counted_days():
    by_day = {date(2026, 12, day): day * 1_000 for day in range(5, 15)}
    assert recent_days(by_day, today=date(2026, 12, 15)) == [day * 1_000 for day in range(8, 15)]


def test_f6_use_no_day_older_than_14_days():
    by_day = {date(2026, 12, 1): 9_000, date(2026, 12, 2): 10_000, date(2026, 12, 3): 11_000}
    assert recent_days(by_day, today=date(2026, 12, 16)) == [10_000, 11_000]


def demo_forecast(feet):
    history = steady_history(DEMO_SUMP, DEMO_SUMP.litres(feet), 12_000, delay=30)
    return make_forecast(history, DEMO_SUMP, after(0))


# F7: not enough data


def test_f7_four_readings_are_not_enough():
    forecast = make_forecast(changing_history([12_000] * 3, 50_000), BIG_SUMP, after(0))
    assert (forecast.readings_missing, forecast.days_missing) == (1, 0)
    assert forecast.run_out is None


def test_f7_one_reading_a_day_with_tap_water_every_day_is_not_enough():
    events = []
    for day in range(10):
        events += [tap(day * 24 + 6), level(day * 24 + 8, 5)]
    forecast = make_forecast(events, SMALL_SUMP, after(9 * 24 + 8))
    assert (forecast.readings_missing, forecast.days_missing) == (0, 3)
    assert forecast.run_out is None


def tap_every_day(days):
    """Readings before and after tap water every day: 6 am, tap water, 8 am."""
    events = []
    for day in range(days):
        events += [level(day * 24 + 6, 3), tap(day * 24 + 6.5), level(day * 24 + 8, 5.5)]
    return events


def test_f7_readings_before_and_after_tap_water_give_a_forecast_on_day_5():
    on_day_4 = make_forecast(tap_every_day(4), SMALL_SUMP, after(3 * 24 + 8))
    on_day_5 = make_forecast(tap_every_day(5), SMALL_SUMP, after(4 * 24 + 8))
    assert (on_day_4.run_out, on_day_4.days_missing) == (None, 1)
    assert on_day_5.run_out is not None


def test_f7_no_messages_at_all():
    forecast = make_forecast([], SMALL_SUMP, after(0))
    assert (forecast.readings_missing, forecast.days_missing, forecast.litres) == (5, 3, None)


def test_f7_the_same_level_every_day_is_not_enough():
    events = [level(day * 24, 4) for day in range(8)]
    forecast = make_forecast(events, SMALL_SUMP, after(7 * 24))
    assert (forecast.run_out, forecast.days_missing) == (None, 3)


# F8: level now


def test_f8_typical_use_since_the_last_reading_is_taken_off():
    history = steady_history(BIG_SUMP, 100_000, 12_000)
    assert make_forecast(history, BIG_SUMP, after(6)).litres == pytest.approx(97_000)


def test_f8_a_tanker_since_the_last_reading_is_added():
    history = steady_history(BIG_SUMP, 100_000, 12_000) + [arrived(3, 10_000)]
    assert make_forecast(history, BIG_SUMP, after(6)).litres == pytest.approx(107_000)


def test_f8_never_above_full():
    history = steady_history(SMALL_SUMP, 8_000, 4_800) + [arrived(5, 10_000)]
    assert make_forecast(history, SMALL_SUMP, after(5)).litres == pytest.approx(10_000)
    assert make_forecast(history, SMALL_SUMP, after(10)).litres == pytest.approx(9_000)


def test_f8_never_below_where_the_pump_stops():
    history = steady_history(SMALL_SUMP, 5_000, 4_800)
    assert make_forecast(history, SMALL_SUMP, after(40)).litres == pytest.approx(1_000)


def test_f8_a_reading_above_full_counts_as_full():
    history = steady_history(SMALL_SUMP, 5_000, 4_800) + [level(1, 7)]
    assert make_forecast(history, SMALL_SUMP, after(1)).litres == pytest.approx(10_000)


def test_f8_a_tanker_after_a_reading_below_the_pump_limit_adds_only_its_own_litres():
    history = steady_history(DEMO_SUMP, DEMO_SUMP.litres(6), 12_000) + [level(1, 0), arrived(1.5, 10_000), arrived(2, 10_000)]
    # 0 + 10,000, then half an hour of use, then 10,000 more
    assert make_forecast(history, DEMO_SUMP, after(2)).litres == pytest.approx(20_000 - 250)


def test_f8_a_reading_below_the_pump_limit_is_shown_as_the_pump_limit():
    history = steady_history(DEMO_SUMP, DEMO_SUMP.litres(6), 12_000) + [level(1, 0.5)]
    forecast = make_forecast(history, DEMO_SUMP, after(2))
    assert forecast.litres == pytest.approx(DEMO_SUMP.pump_limit_litres)
    assert forecast.run_out.hours_left == 0


def test_f8_a_tanker_after_the_water_finished_starts_from_where_the_pump_stops():
    history = steady_history(SMALL_SUMP, 5_000, 4_800) + [finished(10), arrived(30, 5_000)]
    assert make_forecast(history, SMALL_SUMP, after(35)).litres == pytest.approx(1_000 + 5_000 - 1_000)


def test_f8_without_a_typical_use_the_level_is_the_last_reading():
    forecast = make_forecast([level(0, 3), arrived(2, 2_000)], SMALL_SUMP, after(5))
    assert forecast.litres == pytest.approx(7_000)


def test_f8_tap_water_after_the_last_reading_means_ask_for_the_level():
    history = steady_history(SMALL_SUMP, 5_000, 4_800) + [tap(2)]
    forecast = make_forecast(history, SMALL_SUMP, after(3))
    assert (forecast.ask_level, forecast.litres, forecast.run_out) == ("tap", None, None)


def test_f8_a_reading_over_48_hours_old_means_ask_for_the_level():
    history = steady_history(BIG_SUMP, 100_000, 12_000)
    assert make_forecast(history, BIG_SUMP, after(48)).ask_level is None
    forecast = make_forecast(history, BIG_SUMP, after(48.1))
    assert (forecast.ask_level, forecast.litres, forecast.run_out) == ("old", None, None)


# F9: run-out time


def test_f9_the_range_goes_from_high_use_to_low_use():
    # The quartiles are 11,000 and 13,000 litres. 200,000 / 10 = 20,000 litres are out of reach.
    history = changing_history([10_000, 14_000, 12_000, 11_000, 13_000], 20_000 + 33_000)
    run_out = make_forecast(history, BIG_SUMP, after(0)).run_out
    assert (run_out.earliest, run_out.latest) == (after(60.5), after(72))  # 60.9 hours, rounded down


def test_f9_never_one_exact_time():
    history = steady_history(BIG_SUMP, 50_000, 12_000)
    run_out = make_forecast(history, BIG_SUMP, after(0)).run_out
    assert (run_out.earliest, run_out.latest) == (after(60), after(60.5))


# F10: delivery delay


def deliveries(*delays):
    """One delivery after the other, with these delays in hours."""
    events, hours = [], 0
    for delay in delays:
        events += [booked(hours), arrived(hours + delay, 5_000)]
        hours += delay + 1
    return events


def delay_after(*events, now=5_000):
    return make_forecast(events, SMALL_SUMP, after(now)).delay_hours


def test_f10_four_deliveries_are_too_few_so_the_delay_stays_48_hours():
    assert delay_after(*deliveries(10, 12, 20, 40)) == 48


def test_f10_from_five_deliveries_on_use_the_upper_quartile():
    assert delay_after(*deliveries(10, 12, 20, 40, 44)) == pytest.approx(40)


def test_f10_use_only_the_last_10_deliveries():
    # The last 10 give 37.5 hours. All 11 would give 45, and the last 9 would give 30.
    assert delay_after(*deliveries(90, 60, 50, 40, 30, 20, 10, 10, 10, 10, 10)) == pytest.approx(37.5)


def test_f10_an_arrival_belongs_to_the_oldest_open_booking():
    # Two tankers are on the way at the same time, and each one takes 30 hours
    events = []
    for start in range(0, 500, 50):
        events += [booked(start), booked(start + 10)]
        events += [arrived(start + 30, 5_000), arrived(start + 40, 5_000)]
    assert delay_after(*events) == pytest.approx(30)


def test_f10_a_booking_with_no_arrival_in_7_days_is_not_counted():
    lost = booked(-200)
    assert delay_after(lost, *deliveries(10, 10, 10, 10, 10)) == pytest.approx(10)


def test_f10_an_arrival_without_a_booking_is_not_counted():
    assert make_forecast([arrived(0, 5_000)], SMALL_SUMP, after(1)).deliveries == 0


# F11: book-by time


def test_f11_60_hours_left_and_a_48_hour_delay_means_book_now():
    history = steady_history(BIG_SUMP, 20_000 + 30_000, 12_000)
    run_out = make_forecast(history, BIG_SUMP, after(0)).run_out
    assert run_out.hours_left == pytest.approx(60)
    assert run_out.book_now


def test_f11_demo_building_at_6_feet():
    run_out = demo_forecast(6).run_out
    assert (round(run_out.hours_left, 1), round(run_out.hours_to_book, 1)) == (70.7, 28.7)
    assert run_out.book_by == after(28.5)  # rounded down to the half hour
    assert not run_out.book_now


def test_f11_demo_building_at_4_feet():
    run_out = demo_forecast(4).run_out
    assert (round(run_out.hours_left, 1), round(run_out.hours_to_book, 1)) == (43.5, 1.5)


def test_f11_demo_building_at_4_feet_plus_a_10000_litre_tanker():
    a_minute = 1 / 60
    history = steady_history(DEMO_SUMP, DEMO_SUMP.litres(4), 12_000, delay=30) + [arrived(a_minute, 10_000)]
    run_out = make_forecast(history, DEMO_SUMP, after(a_minute)).run_out
    assert (round(run_out.hours_left, 1), round(run_out.hours_to_book, 1)) == (63.5, 21.5)


def test_f11_a_book_by_time_that_has_passed_means_book_now():
    assert demo_forecast(3).run_out.book_now


def test_f11_never_show_a_book_by_time_that_has_passed():
    # At 4 feet the exact time is 1:29 am. At 1:10 am it rounds down to 1:00 am, which is gone.
    history = steady_history(DEMO_SUMP, DEMO_SUMP.litres(4), 12_000, delay=30)
    run_out = make_forecast(history, DEMO_SUMP, after(1 + 10 / 60)).run_out
    assert run_out.hours_to_book > 0
    assert run_out.book_now


def test_f11_a_tiny_decimal_error_does_not_cost_half_an_hour():
    assert round_down(after(72) - timedelta(microseconds=1)) == after(72)
    assert round_down(after(72) - timedelta(minutes=1)) == after(71.5)


# F12: if tap water comes as usual


def test_f12_the_line_needs_3_measured_supplies():
    two = make_forecast(history_with_tap(2, 8_000), BIG_SUMP, after(0)).run_out
    three = make_forecast(history_with_tap(3, 8_000), BIG_SUMP, after(0)).run_out
    assert two.days_with_tap is None
    # Measured: 8,000 came and 1,000 was used meanwhile. So 3 x 7,000 / 7 = 3,000 a day.
    assert three.days_with_tap == pytest.approx(80_000 / (12_000 - 3_000), rel=0.01)


def test_f12_the_book_by_time_does_not_count_on_tap_water():
    run_out = make_forecast(history_with_tap(3, 8_000), BIG_SUMP, after(0)).run_out
    assert run_out.hours_left == pytest.approx(80_000 / 12_000 * 24, rel=0.01)


def test_f12_say_so_when_tap_water_covers_the_whole_use():
    run_out = make_forecast(history_with_tap(7, 14_000), BIG_SUMP, after(0)).run_out
    assert run_out.tap_covers_use
    assert run_out.days_with_tap is None


def test_f12_tap_water_with_readings_over_4_hours_apart_is_not_measured():
    events = steady_history(BIG_SUMP, 100_000, 12_000)
    for hours in (-90, -66, -42):
        events += [big_level(hours, 95_000), tap(hours + 1), big_level(hours + 4.1, 99_000)]
    run_out = make_forecast(events, BIG_SUMP, after(0)).run_out
    assert (run_out.days_with_tap, run_out.tap_covers_use) == (None, False)


def test_f12_a_level_that_did_not_rise_is_not_a_measured_supply():
    events = steady_history(BIG_SUMP, 100_000, 12_000)
    for hours in (-90, -66, -42):
        events += [big_level(hours, 95_000), tap(hours + 1), big_level(hours + 2, 94_000)]
    assert make_forecast(events, BIG_SUMP, after(0)).run_out.days_with_tap is None


# F13: tanker on the way


def test_f13_show_when_the_booked_tanker_is_expected():
    history = steady_history(DEMO_SUMP, DEMO_SUMP.litres(6), 12_000, delay=30) + [booked(1)]
    booking = make_forecast(history, DEMO_SUMP, after(2)).booking
    assert booking.expected == after(31)
    assert not booking.late


def test_f13_with_two_bookings_the_older_one_is_expected_first():
    booking = make_forecast([booked(0), booked(20)], SMALL_SUMP, after(21)).booking
    assert booking.expected == after(48)


def test_f13_warn_if_the_water_may_finish_first():
    at_6_feet = steady_history(DEMO_SUMP, DEMO_SUMP.litres(6), 12_000, delay=30) + [booked(1)]
    at_2_feet = steady_history(DEMO_SUMP, DEMO_SUMP.litres(2), 12_000, delay=30) + [booked(1)]
    assert not make_forecast(at_6_feet, DEMO_SUMP, after(2)).may_finish_first
    assert make_forecast(at_2_feet, DEMO_SUMP, after(2)).may_finish_first


def test_f13_a_late_tanker_and_low_water_give_the_warning_too():
    # Expected at hour 31. At hour 36 it has not come.
    history = steady_history(DEMO_SUMP, DEMO_SUMP.litres(6), 12_000, delay=30) + [booked(1)]
    low, enough = history + [level(28, 2)], history + [level(28, 5)]
    assert make_forecast(low, DEMO_SUMP, after(36)).may_finish_first
    assert not make_forecast(enough, DEMO_SUMP, after(36)).may_finish_first


def test_f13_late_is_counted_from_the_exact_time():
    # Booked at 0:20, so expected at 0:20 two days later. The screen shows 0:00.
    events = [booked(20 / 60)]
    assert not make_forecast(events, SMALL_SUMP, after(48 + 12)).booking.late
    assert make_forecast(events, SMALL_SUMP, after(48 + 12 + 20 / 60)).booking.late


def test_f13_ask_if_the_tanker_came_when_it_is_12_hours_late():
    events = [booked(0)]
    assert not make_forecast(events, SMALL_SUMP, after(48 + 11.9)).booking.late
    assert make_forecast(events, SMALL_SUMP, after(48 + 12)).booking.late


def test_f13_an_arrival_closes_the_booking():
    assert make_forecast([booked(0), arrived(20, 5_000)], SMALL_SUMP, after(21)).booking is None


def test_f13_after_7_days_a_booking_is_no_longer_open():
    assert make_forecast([booked(0)], SMALL_SUMP, after(7 * 24)).booking is not None
    assert make_forecast([booked(0)], SMALL_SUMP, after(7 * 24 + 1)).booking is None


# F14: small sump


def test_f14_a_full_small_sump_can_still_mean_book_now():
    history = steady_history(SMALL_SUMP, 10_000, 5_000)
    run_out = make_forecast(history, SMALL_SUMP, after(0)).run_out
    assert run_out.hours_left == pytest.approx(43.2)
    assert run_out.book_now
    assert run_out.small_sump


def test_f14_a_full_sump_that_lasts_just_as_long_as_needed_is_small_too():
    # 9,000 usable litres at 3,600 a day last 60 hours: 48 for the tanker and 12 to be safe
    run_out = make_forecast(steady_history(SMALL_SUMP, 10_000, 3_600), SMALL_SUMP, after(0)).run_out
    assert run_out.book_now
    assert run_out.small_sump


def test_f14_the_demo_sump_is_not_small():
    assert not demo_forecast(6).run_out.small_sump


# The history itself


def test_messages_can_come_in_any_order():
    history = steady_history(DEMO_SUMP, DEMO_SUMP.litres(6), 12_000, delay=30)
    assert make_forecast(history[::-1], DEMO_SUMP, after(0)) == make_forecast(history, DEMO_SUMP, after(0))


def test_at_the_same_time_the_tanker_comes_before_the_reading():
    # Someone reads the level after the tanker has filled the sump
    events = in_time_order([level(12, 5), tap(12), arrived(12, 5_000)])
    assert [event.kind for event in events] == ["tap", "arrived", "level"]


def test_messages_from_the_future_are_ignored():
    history = steady_history(DEMO_SUMP, DEMO_SUMP.litres(6), 12_000, delay=30)
    later = [level(5, 1), booked(6), tap(7)]
    assert make_forecast(history + later, DEMO_SUMP, after(0)) == make_forecast(history, DEMO_SUMP, after(0))


def test_water_finished_is_the_last_news_until_a_tanker_comes():
    history = steady_history(SMALL_SUMP, 5_000, 4_800) + [finished(10)]
    assert make_forecast(history, SMALL_SUMP, after(11)).finished
    assert not make_forecast(history + [arrived(12, 5_000)], SMALL_SUMP, after(13)).finished


# D2: the "book by" mark in the drawing


def test_d2_the_book_by_mark_is_the_level_at_which_you_must_book():
    # 5,437 litres out of reach, plus 42 hours at 500 litres an hour
    assert round(demo_forecast(6).run_out.book_by_litres) == 5_437 + 21_000


def test_d2_the_mark_stays_inside_a_small_sump():
    history = steady_history(SMALL_SUMP, 10_000, 5_000)
    assert make_forecast(history, SMALL_SUMP, after(0)).run_out.book_by_litres == 10_000
