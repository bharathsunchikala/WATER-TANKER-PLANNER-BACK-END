"""Tests for the limits that keep strangers from running up the AI bill (SPEC.md, T5)."""

from datetime import timedelta

from app.limits import Limits
from tests.histories import after


def test_t5_30_messages_an_hour_for_each_visitor():
    limits = Limits()
    assert all(limits.may_send("a", after(0)) for _ in range(30))
    assert not limits.may_send("a", after(0.9))
    assert limits.may_send("b", after(0.9))
    assert limits.may_send("a", after(1.01))


def test_t5_a_refused_message_does_not_count():
    limits = Limits()
    for minute in range(30):
        limits.may_send("a", after(0) + timedelta(minutes=minute))
    for _ in range(100):
        limits.may_send("a", after(0.75))
    assert limits.may_send("a", after(1.01))


def test_t5_5_ai_reads_a_day_for_each_visitor():
    limits = Limits()
    assert all(limits.may_ask_ai("a", after(9)) for _ in range(5))
    assert not limits.may_ask_ai("a", after(23.9))
    assert limits.may_ask_ai("b", after(23.9))
    assert limits.may_ask_ai("a", after(24))  # a new day in India


def test_t5_50_ai_reads_a_day_for_all_visitors_together():
    limits = Limits()
    assert all(limits.may_ask_ai(f"visitor {n}", after(9)) for n in range(50))
    assert not limits.may_ask_ai("someone new", after(9))
    assert limits.may_ask_ai("someone new", after(24))


def test_t5_a_refused_visitor_does_not_use_up_the_reads_of_others():
    limits = Limits()
    for _ in range(500):
        limits.may_ask_ai("a", after(9))
    assert all(limits.may_ask_ai(f"visitor {n}", after(9)) for n in range(45))


def test_t5_old_visitors_are_forgotten():
    limits = Limits()
    for n in range(1_000):
        limits.may_send(f"visitor {n}", after(0))
    limits.may_send("a", after(2))
    assert len(limits.messages) == 1
