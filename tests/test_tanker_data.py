"""Tests for the public tanker data (SPEC.md, section 10)."""

from tools.prepare_tanker_data import prepare

SMALL_COPY = {
    "_fetched": "2026-11-03",
    "monthly": [
        {"month": "2022-10", "label": "Oct 2022", "bookings": 100, "delivered": 99, "fulfilment_pct": 99.0},
        {"month": "2022-11", "label": "Nov 2022", "bookings": 110, "delivered": 110, "fulfilment_pct": 100.0},
        {"month": "2023-01", "label": "Jan 2023", "bookings": 120, "delivered": 60, "fulfilment_pct": 50.0},
    ],
    "eras": [
        {"from": "Jan 2022", "to": "Jan 2026", "sections": [
            {"section": "KONDAPUR (DIV 15)", "division": "15", "bookings": 9, "delivered": 8, "months_reporting": 48},
            {"section": "MADHAPUR", "division": "15", "bookings": 5, "delivered": 5, "months_reporting": 32},
        ]},
        {"from": "Feb 2026", "to": "Oct 2026", "sections": [
            {"section": "KONDAPUR (NEW)", "division": "90", "bookings": 7, "delivered": 7, "months_reporting": 3},
        ]},
    ],
}  # fmt: skip


def test_p3_an_empty_month_is_a_gap_and_not_a_number():
    months = prepare(SMALL_COPY, "KONDAPUR")["months"]
    assert [month["month"] for month in months] == ["2022-10", "2022-11", "2022-12", "2023-01"]
    assert months[2] == {"month": "2022-12", "booked": None, "delivered": None}


def test_p4_every_section_keeps_its_own_name_and_period():
    sections = prepare(SMALL_COPY, "KONDAPUR")["sections"]
    assert sections == [
        {"name": "KONDAPUR (DIV 15)", "from": "Jan 2022", "to": "Jan 2026", "months": 48, "booked": 9, "delivered": 8},
        {"name": "KONDAPUR (NEW)", "from": "Feb 2026", "to": "Oct 2026", "months": 3, "booked": 7, "delivered": 7},
    ]
