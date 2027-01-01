"""Tests for the check once an hour (SPEC.md, W5 to W7)."""

from datetime import date, timedelta

import pytest

from app import database
from app.hourly import check_everything
from app.settings import Settings
from tests.database_help import add_building, needs_database
from tests.histories import DEMO_SUMP, after, arrived, booked, level, steady_history
from tests.test_webhook import PretendMail, PretendWhatsApp

pytestmark = needs_database

SETTINGS = Settings(owner_email="owner@example.com", site_address="https://example.com")


@pytest.fixture
def world(db):
    """The size of the demo building, with 4 feet of water: the book-by time is 1.5 hours away."""
    building = add_building(db, full_litres=DEMO_SUMP.full_litres, full_depth_ft=8)
    database.save_events(db, building.id, steady_history(DEMO_SUMP, DEMO_SUMP.litres(4), 12_000, delay=30))
    database.add_person(db, building.id, "Ravi", "watchman", "en")
    database.add_person(db, building.id, "Sita", "committee", "en", "sita@example.com")
    return World(db, building)


class World:
    def __init__(self, db, building):
        self.db, self.building, self.mail, self.whatsapp = db, building, PretendMail(), PretendWhatsApp()

    def check(self, hours, settings=SETTINGS):
        check_everything(self.db, settings, self.mail, self.whatsapp, after(hours))

    def add(self, *events):
        database.save_events(self.db, self.building.id, events)


def test_w5_the_committee_gets_an_email(world):
    world.check(0)
    [(to, subject, lines)] = world.mail.sent
    assert (to, subject) == ("sita@example.com", "Book by 1:00 AM today")
    assert lines[0] == "Book by 1:00 AM today"
    assert any("The water will finish between" in line for line in lines)
    assert lines[-1] == f"https://example.com/building/{world.building.code}"


def test_w6_nobody_gets_the_same_alert_every_hour(world):
    for hours in range(6):
        world.check(hours)
    assert len(world.mail.sent) == 1


def test_w6_the_next_alert_comes_after_a_booking(world):
    world.check(0)
    world.add(booked(1), arrived(9, 5_000))
    world.check(2)
    assert len(world.mail.sent) == 1
    world.check(10)
    assert len(world.mail.sent) == 2


def test_w6_a_booking_that_was_confirmed_after_the_alert_counts_too(world):
    world.check(0.5)
    world.add(booked(0.4))  # sent before the alert, but the "yes" came later
    for hours in range(1, 200, 6):
        world.add(level(hours, 4 if hours < 100 else 3))
        world.check(hours + 0.5)
    # One at the start, and one when the booked tanker was 12 hours late
    assert len(world.mail.sent) == 2


def test_no_alert_when_there_is_enough_water(world):
    world.add(level(0.5, 7))
    world.check(1)
    assert world.mail.sent == []


def test_w5_whatsapp_only_within_24_hours_of_the_last_message(world):
    sita = database.load_people(world.db, world.building.id)[1]
    database.join(world.db, sita.join_code, "IN.2")
    database.update_person(world.db, sita.id, None, after(-25))
    world.check(0)
    assert world.whatsapp.sent == [] and len(world.mail.sent) == 1

    world.add(booked(1), arrived(9, 5_000))
    database.update_person(world.db, sita.id, None, after(-13))
    world.check(10)
    assert [user for user, _ in world.whatsapp.sent] == ["IN.2"]


def test_w7_the_owner_hears_when_an_alert_can_not_go_out_on_whatsapp(world):
    sita = database.load_people(world.db, world.building.id)[1]
    database.join(world.db, sita.join_code, "IN.2")
    database.update_person(world.db, sita.id, None, after(-1))
    world.whatsapp.works = False
    world.check(0)
    assert [to for to, _, _ in world.mail.sent] == ["sita@example.com", "owner@example.com"]


def test_an_alert_that_nobody_got_is_tried_again(world):
    world.mail.works = False
    world.check(0)
    world.mail.works = True
    world.check(1)
    world.check(2)
    assert len(world.mail.sent) == 2


def test_d4_the_alert_is_in_the_persons_language(world):
    database.add_person(world.db, world.building.id, "Lakshmi", "committee", "te", "lakshmi@example.com")
    world.check(0)
    assert {subject for _, subject, _ in world.mail.sent} == {"Book by 1:00 AM today", "ఈరోజు 1:00 AM లోపు బుక్ చేయండి"}


def test_one_broken_building_does_not_stop_the_others(world, monkeypatch):
    broken = add_building(world.db)
    load = database.load_events
    monkeypatch.setattr(database, "load_events", lambda db, id: 1 / 0 if id == broken.id else load(db, id))
    monkeypatch.setattr(database, "all_buildings", lambda db: [broken, world.building])
    world.check(0)
    assert len(world.mail.sent) == 1


def test_w7_two_reminders_in_60_days(world):
    world.add(level(0.1, 8))
    settings = Settings(owner_email="owner@example.com", whatsapp_key_ends=date(2027, 2, 1))
    for day in range(60):
        world.check(day * 24, settings)
    assert [subject for _, subject, _ in world.mail.sent if "key" in subject] == ["The WhatsApp key ends soon"] * 2


def test_w7_the_reminders_come_a_week_before_and_on_the_last_day(world):
    world.add(level(0.1, 8))
    settings = Settings(owner_email="owner@example.com", whatsapp_key_ends=date(2026, 12, 24))
    days = []
    for day in range(15):
        world.mail.sent.clear()
        world.check(day * 24 + 1, settings)
        if any("key" in subject for _, subject, _ in world.mail.sent):
            days.append(14 + day)
    assert days == [17, 24]


def test_w7_a_reminder_that_could_not_be_sent_is_tried_again(world):
    world.add(level(0.1, 8))
    settings = Settings(owner_email="owner@example.com", whatsapp_key_ends=date(2026, 12, 21))
    world.mail.works = False
    world.check(1, settings)
    world.mail.works = True
    world.check(2, settings)
    world.check(3, settings)
    assert len(world.mail.sent) == 2


@pytest.mark.parametrize(("days_left", "emails"), [(8, 0), (7, 1), (3, 1), (0, 1), (-2, 1)])
def test_w7_a_reminder_before_the_whatsapp_key_ends(world, days_left, emails):
    world.add(level(0.1, 8))
    ends = date(2026, 12, 14) + timedelta(days=days_left)
    settings = Settings(owner_email="owner@example.com", whatsapp_key_ends=ends)
    for hours in (1, 2, 3):
        world.check(hours, settings)
    assert [to for to, _, _ in world.mail.sent] == ["owner@example.com"] * emails


def test_old_message_ids_are_forgotten(world):
    world.db.execute("INSERT INTO seen_messages VALUES ('old', now() - interval '11 days'), ('new', now())")
    world.check(0)
    assert world.db.execute("SELECT id_hash FROM seen_messages").fetchall() == [("new",)]
