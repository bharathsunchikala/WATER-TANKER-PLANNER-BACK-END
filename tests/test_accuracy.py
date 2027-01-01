"""Tests for comparing old forecasts with real readings (SPEC.md, section 8)."""

import pytest

from app.accuracy import SavedForecast, compare, forecast_to_save, replay
from tests.histories import BIG_SUMP, SMALL_SUMP, after, arrived, big_level, changing_history, level, steady_history, tap


def saved(hours, litres, typical=12_000, last_day=10_000):
    return SavedForecast(after(hours), litres, typical, last_day)


# A2 and A3: what is saved


def test_a2_a_forecast_is_saved_with_the_level_and_the_typical_use():
    events = changing_history([10_000, 14_000, 12_000, 11_000, 13_000], 100_000)
    assert forecast_to_save(events, BIG_SUMP, after(0)) == SavedForecast(
        after(0), pytest.approx(100_000), pytest.approx(12_000), pytest.approx(13_000)
    )


def test_a3_the_baseline_uses_the_last_counted_day():
    events = changing_history([12_000, 12_000, 12_000, 9_000], 100_000)
    assert forecast_to_save(events, BIG_SUMP, after(0)).last_day_use == pytest.approx(9_000)


def test_a2_without_a_forecast_nothing_is_saved():
    assert forecast_to_save([level(0, 4)], SMALL_SUMP, after(0)) is None


# A4: which reading


def test_a4_compare_with_the_reading_closest_to_24_hours_later():
    events = [big_level(0, 100_000), big_level(22, 89_000), big_level(25, 88_000), big_level(47, 77_000)]
    result = compare([saved(0, 100_000)], events, BIG_SUMP, hours=24)
    # At 25 hours: 100,000 - 12,500 = 87,500. The baseline says 100,000 - 10,416.7 = 89,583.3.
    assert result.count == 1
    assert result.planner_error == pytest.approx(500)
    assert result.baseline_error == pytest.approx(1_583.3, abs=0.1)
    assert result.planner_closer == 1


def test_a4_a_reading_more_than_3_hours_away_is_not_used():
    events = [big_level(0, 100_000), big_level(20.9, 90_000), big_level(27.1, 86_000)]
    assert compare([saved(0, 100_000)], events, BIG_SUMP, hours=24).count == 0
    assert compare([saved(0, 100_000)], [*events, big_level(27, 86_000)], BIG_SUMP, hours=24).count == 1


def test_a4_48_hours():
    events = [big_level(0, 100_000), big_level(24, 88_000), big_level(48, 74_000)]
    result = compare([saved(0, 100_000)], events, BIG_SUMP, hours=48)
    assert (result.count, result.planner_error) == (1, pytest.approx(2_000))


# A5: water that came in between


def test_a5_a_tanker_in_between_is_added_to_both():
    events = [big_level(0, 100_000), arrived(5, 10_000), big_level(24, 97_000)]
    result = compare([saved(0, 100_000)], events, BIG_SUMP, hours=24)
    assert (result.planner_error, result.baseline_error) == (pytest.approx(1_000), pytest.approx(3_000))


def test_a5_measured_tap_water_is_added_to_both():
    # 6 am to 8 am: the level goes from 97,000 to 107,000. The use in those 2 hours is already inside the difference.
    events = [big_level(0, 100_000), big_level(6, 97_000), tap(6.5), big_level(8, 107_000), big_level(24, 99_000)]
    result = compare([saved(0, 100_000)], events, BIG_SUMP, hours=24)
    # 100,000 + 10,000 - 22 hours at 500 litres = 99,000
    assert (result.count, result.planner_error) == (1, pytest.approx(0, abs=0.1))


@pytest.mark.parametrize(
    "between",
    [
        [tap(5)],  # nobody measured it
        [big_level(6, 95_000), big_level(9, 99_000)],  # the level rose, and nobody said why
        [big_level(6, 195_000), arrived(6.1, 10_000), big_level(7, 199_000)],  # the tanker did not fit
    ],
)
def test_a5_unknown_water_leaves_the_comparison_out(between):
    result = compare([saved(0, 100_000)], [big_level(0, 100_000), *between, big_level(24, 90_000)], BIG_SUMP, hours=24)
    assert (result.count, result.left_out) == (0, 1)


def test_the_prediction_never_goes_below_where_the_pump_stops():
    events = [level(0, 3), level(24, 0.6)]
    result = compare([saved(0, 5_000, typical=8_000, last_day=4_000)], events, SMALL_SUMP, hours=24)
    assert (result.planner_error, result.baseline_error) == (pytest.approx(0), pytest.approx(0))
    assert result.planner_closer == 0  # a draw is not a win


def test_a5_a_tanker_after_a_very_low_reading_adds_only_its_own_litres():
    # 0 feet, although the pump stops at 1,000 litres. Then 5,000 litres, and exactly the typical use after that.
    history = steady_history(SMALL_SUMP, 5_000, 2_400)
    events = [*history, level(1, 0), arrived(2, 5_000), level(25, SMALL_SUMP.feet(5_000 - 2_300))]
    forecast = forecast_to_save(events, SMALL_SUMP, after(1))
    assert forecast.litres == 0
    assert compare([forecast], events, SMALL_SUMP, hours=24).planner_error == pytest.approx(0, abs=1)


# A6 and A7: the summary


def test_a6_errors_are_averages_and_a_share_of_the_sump():
    events = [big_level(0, 100_000), big_level(24, 89_000), big_level(48, 80_000)]
    result = compare([saved(0, 100_000), saved(24, 89_000)], events, BIG_SUMP, hours=24)
    # Errors: 1,000 and 3,000 litres. The baseline: 1,000 and 1,000.
    assert (result.count, result.planner_error, result.baseline_error) == (2, pytest.approx(2_000), pytest.approx(1_000))
    assert (result.planner_share, result.baseline_share) == (pytest.approx(0.01), pytest.approx(0.005))


def test_a7_too_early_to_judge_with_fewer_than_10():
    def after_days(days):
        events = [big_level(day * 24, 190_000 - day * 12_000) for day in range(days + 1)]
        return compare([saved(day * 24, 190_000 - day * 12_000) for day in range(days)], events, BIG_SUMP, hours=24)

    assert (after_days(9).count, after_days(9).verdict) == (9, "too_early")
    assert (after_days(10).count, after_days(10).verdict) == (10, "planner_better")


def test_a7_say_so_when_the_baseline_does_better():
    events = [big_level(day * 24, 190_000 - day * 10_000) for day in range(12)]
    forecasts = [saved(day * 24, 190_000 - day * 10_000) for day in range(11)]
    assert compare(forecasts, events, BIG_SUMP, hours=24).verdict == "baseline_better"


def test_nothing_to_compare():
    result = compare([], [], BIG_SUMP, hours=24)
    assert (result.count, result.left_out, result.planner_error, result.verdict) == (0, 0, None, "too_early")


# A8: readings that were noted on paper


def test_a8_a_replay_uses_only_readings_from_before_its_own_time():
    events = changing_history([12_000, 12_000, 12_000, 12_000, 9_000, 15_000], 100_000)
    replayed = replay(events, BIG_SUMP)
    # The first forecast needs 5 readings, so it is at the fifth one. Later days do not change it.
    assert replayed[0] == forecast_to_save(events[:5], BIG_SUMP, events[4].time)
    assert [forecast.time for forecast in replayed] == [event.time for event in events[4:]]


def test_a7_a_draw_is_not_a_win_for_anyone():
    events = [big_level(day * 24, 190_000 - day * 11_000) for day in range(12)]
    forecasts = [saved(day * 24, 190_000 - day * 11_000, typical=12_000, last_day=10_000) for day in range(11)]
    assert compare(forecasts, events, BIG_SUMP, hours=24).verdict == "draw"
