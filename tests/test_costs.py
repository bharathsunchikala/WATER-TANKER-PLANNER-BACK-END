"""Tests for the cost of tankers (SPEC.md, section 9)."""

import pytest

from app.costs import BOARD_PRICES, Delivery, Prices, month_costs
from tests.histories import after

PRIVATE = Prices(for_5000=1_500, for_10000=2_800)
DECEMBER = (2026, 12)


def costs(*deliveries, private=PRIVATE, flats=10):
    return month_costs(deliveries, DECEMBER, BOARD_PRICES, private, flats)


def board(litres, hours=0):
    return Delivery(after(hours), litres, private=False)


def private(litres, hours=0):
    return Delivery(after(hours), litres, private=True)


def test_c1_water_board_prices():
    assert costs(board(5_000)).total == 500
    assert costs(board(10_000)).total == 1_000


def test_c1_other_sizes_cost_in_proportion():
    assert costs(board(6_000)).total == 600
    assert costs(board(20_000)).total == 2_000
    assert costs(private(20_000)).total == 5_600


def test_c2_without_a_private_price_nothing_is_made_up():
    month = costs(board(5_000), private(10_000), private=None)
    assert month.total is None
    assert month.per_flat is None
    assert month.if_all_board == 1_500
    assert month.if_all_private is None


def test_c2_the_private_price_is_only_needed_for_private_tankers():
    assert costs(board(5_000), private=None).total == 500


def test_c3_the_month():
    month = costs(board(5_000), board(10_000), private(10_000))
    assert (month.tankers, month.litres) == (3, 25_000)
    assert month.total == 500 + 1_000 + 2_800
    assert month.per_flat == 430
    assert month.if_all_board == 2_500
    assert month.if_all_private == 1_500 + 2_800 + 2_800


def test_c3_only_this_month_counts_in_india_time():
    # The month starts at midnight in India, which is still the evening before in London
    start, end = -13 * 24, 18 * 24  # 1 December and 1 January, counted from 14 December
    month = costs(board(5_000, start - 0.1), board(5_000, start), board(5_000, end - 0.1), board(5_000, end))
    assert month.tankers == 2


def test_c3_a_month_without_tankers():
    month = costs(private=None)
    assert (month.tankers, month.total, month.per_flat) == (0, 0, 0)


@pytest.mark.parametrize("litres", [500, 7_500, 50_000])
def test_every_size_has_a_price(litres):
    assert costs(board(litres)).total == pytest.approx(litres / 10)
