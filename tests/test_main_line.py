"""Tests for the one line the screen shows (SPEC.md, section 5)."""

from app.forecast import make_forecast
from app.main_line import main_line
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


def demo(feet, *later):
    """The demo building at midnight: this many feet, 12,000 litres a day, tankers take 30 hours."""
    return steady_history(DEMO_SUMP, DEMO_SUMP.litres(feet), 12_000, delay=30) + list(later)


def line_at(hours, events, sump=DEMO_SUMP):
    return main_line(make_forecast(events, sump, after(hours)))


def words(line):
    return " ".join(line.details)


# One test for each row of the table


def test_row_1_the_last_reading_is_old():
    line = line_at(50, demo(6))
    assert (line.code, line.text) == ("new_level", "Please send a new level")
    assert line.details == ["The last level is from 12:00 AM on Monday, 14 December. That is over 48 hours ago."]


def test_row_1_tap_water_came_after_the_last_reading():
    line = line_at(3, demo(6, tap(2)))
    assert (line.code, line.text) == ("new_level", "Please send a new level")
    assert line.details == ["Tap water came after the last level, so we don't know how full the sump is."]


def test_row_2_water_finished():
    line = line_at(11, demo(6, finished(10)))
    assert (line.code, line.text) == ("finished", "Water finished. Book now")


def test_row_2_water_finished_and_a_tanker_is_booked():
    line = line_at(11, demo(6, booked(8), finished(10)))
    assert (line.code, line.text) == ("finished", "Water finished. Tanker expected by 2:00 PM tomorrow")


def test_row_2_a_tanker_that_should_be_here_by_now():
    line = line_at(34, demo(6, booked(1), finished(20)))
    assert line.text == "Water finished. The tanker was expected by 7:00 AM today"


def test_row_2_water_that_has_finished_can_not_finish_first():
    assert line_at(11, demo(6, booked(8), finished(10))).details == []


def test_row_3_tanker_booked():
    line = line_at(2, demo(6, booked(1)))
    assert (line.code, line.text) == ("booked", "Tanker booked. Expected by 7:00 AM tomorrow")


def test_row_4_not_enough_data():
    events = [level(0, 4), level(12, 3.5)]
    line = line_at(13, events, SMALL_SUMP)
    assert (line.code, line.text) == ("not_enough", "Not enough data yet")
    assert line.details == ["Levels still needed: 3.", "Days with good readings still needed: 3."]


def test_row_4_show_only_what_is_missing():
    line = line_at(0, changing_history([12_000] * 3, 50_000), BIG_SUMP)
    assert line.details == ["Levels still needed: 1."]


def test_row_5_book_now():
    line = line_at(0, demo(3))
    assert (line.code, line.text) == ("book_now", "Book now")


def test_row_6_book_by():
    line = line_at(0, demo(6))
    assert (line.code, line.text) == ("book_by", "Book by 4:30 AM tomorrow")


# The first true row wins


def test_an_old_reading_comes_before_water_finished():
    assert line_at(59, demo(6, finished(10))).code == "new_level"


def test_an_old_reading_comes_before_a_booked_tanker():
    assert line_at(50, demo(6, booked(40))).code == "new_level"


def test_water_finished_comes_before_a_booked_tanker():
    assert line_at(11, demo(6, booked(8), finished(10))).code == "finished"


def test_a_booked_tanker_comes_before_not_enough_data():
    assert line_at(2, [level(0, 4), booked(1)], SMALL_SUMP).code == "booked"


def test_a_booked_tanker_replaces_book_now():
    assert line_at(2, demo(3, booked(1))).code == "booked"


def test_after_the_tanker_came_the_forecast_is_back():
    assert line_at(21, demo(6, booked(1), arrived(20, 10_000))).code == "book_by"


def test_no_messages_at_all_means_not_enough_data():
    assert line_at(0, []).code == "not_enough"


# The smaller lines


def test_f9_the_run_out_range_is_shown():
    line = line_at(0, changing_history([10_000, 14_000, 12_000, 11_000, 13_000], 100_000), BIG_SUMP)
    # 80,000 usable litres at 13,000 and at 11,000 a day
    assert "The water will finish between 3:30 AM on Sunday, 20 December and 6:30 AM on Monday, 21 December." in line.details


def test_f10_the_delivery_delay_is_explained():
    assert "A tanker takes about 30 hours to come. We add 12 hours to be safe." in line_at(0, demo(6)).details


def test_f13_warn_when_the_water_may_finish_first():
    warning = "The water may finish before the tanker comes."
    assert warning in line_at(2, demo(2, booked(1))).details
    assert warning not in line_at(2, demo(6, booked(1))).details


def test_f13_a_tanker_that_should_be_here_by_now():
    line = line_at(32, demo(6, booked(1)))
    assert line.text == "Tanker booked. It was expected by 7:00 AM today"
    assert "Did the tanker come?" not in words(line)


def test_f13_ask_when_the_tanker_is_12_hours_late():
    line = line_at(43, demo(6, booked(1)))
    assert "The tanker is over 12 hours late. Did the tanker come?" in line.details


def test_f14_explain_why_a_small_sump_always_says_book_now():
    line = line_at(0, steady_history(SMALL_SUMP, 10_000, 5_000), SMALL_SUMP)
    assert line.code == "book_now"
    assert (
        "Even a full sump lasts only 43 hours here. A tanker needs 48 hours, and we add 12 to be safe. "
        "So book the next tanker as soon as one has come." in line.details
    )


def test_d2_the_small_sump_is_explained_whenever_the_mark_is_at_the_top():
    history = steady_history(SMALL_SUMP, 10_000, 5_000)
    for later in (booked(1), finished(1)):
        assert "Even a full sump lasts only 43 hours here." in words(line_at(2, [*history, later], SMALL_SUMP))


def test_the_water_is_as_low_as_the_pump_can_reach():
    line = line_at(1, demo(6, level(1, 0.5)))
    assert line.code == "book_now"
    assert "The water is down to where the pump stops." in line.details


def test_f12_how_long_the_water_lasts_if_tap_water_comes_as_usual():
    # 80,000 usable litres, 12,000 a day used and 9,000 a day measured from the tap
    line = line_at(0, history_with_tap(7, 10_000), BIG_SUMP)
    assert "If tap water comes as usual, the water lasts about 26.7 days." in line.details


def test_f12_never_say_about_0_days():
    # The pump stops at 20,000 litres, and this is just above it
    line = line_at(1, history_with_tap(7, 10_000) + [big_level(1, 20_050)], BIG_SUMP)
    assert "0 days" not in words(line)


def test_f12_more_than_a_month_is_not_counted_in_days():
    # 11,000 a day from the tap leaves only 1,000 a day
    line = line_at(0, history_with_tap(7, 12_000), BIG_SUMP)
    assert "If tap water comes as usual, the water lasts more than a month." in line.details


def test_f12_tap_water_that_covers_everything():
    line = line_at(0, history_with_tap(7, 14_000), BIG_SUMP)
    assert "If tap water comes as usual, it covers all the water you use." in line.details
