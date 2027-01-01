"""Tests with a real PostgreSQL. They run only when TEST_DATABASE_URL is set, as it is on GitHub."""

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import database, setup_building
from app.api import create_app
from app.forecast import Sump
from app.settings import Settings
from tests.database_help import URL, add_building, needs_database
from tests.histories import SMALL_SUMP, after, arrived, booked, finished, level, steady_history, tap

pytestmark = needs_database


def test_a_building_and_its_sump(db):
    building = add_building(db)
    found = database.find_building(db, building.code)
    assert found == building
    assert found.sump == Sump(10_000, 6)


def test_the_link_code_is_long_and_random(db):
    codes = {add_building(db).code for _ in range(20)}
    assert len(codes) == 20
    assert all(len(code) == 32 and code.isalnum() for code in codes)  # a "-" at the start would look like an option


def test_an_unknown_code_finds_nothing(db):
    assert database.find_building(db, "nope") is None


def test_events_come_back_as_they_were_saved(db):
    building = add_building(db)
    events = [booked(0), arrived(20, 5_000), level(21, 4.5), tap(30), finished(40)]
    database.save_events(db, building.id, events)
    assert database.load_events(db, building.id) == events


def test_events_belong_to_one_building(db):
    first, second = add_building(db), add_building(db)
    database.save_events(db, first.id, [level(0, 3)])
    assert database.load_events(db, second.id) == []


def test_creating_the_tables_twice_keeps_the_data(db):
    building = add_building(db)
    database.create_tables(db)
    assert database.find_building(db, building.code)


@pytest.mark.parametrize("bad", [level(0, -1), arrived(0, -5), arrived(0, None), level(0, None)])
def test_the_database_refuses_impossible_events(db, bad):
    building = add_building(db)
    with pytest.raises(psycopg.errors.CheckViolation):
        database.save_events(db, building.id, [bad])


def test_residents_see_the_main_screen_with_the_private_link(db):
    building = add_building(db)
    database.save_events(db, building.id, steady_history(SMALL_SUMP, 8_000, 2_000))
    db.commit()
    web = TestClient(create_app(Settings(database_url=URL), clock=lambda: after(0)))
    answer = web.get(f"/api/buildings/{building.code}?language=en")
    assert answer.status_code == 200
    assert answer.json()["screen"]["text"] == "Book by 12:00 AM tomorrow"
    assert "Test house" not in answer.text  # S8: the building is not named
    assert "noindex" in answer.headers["x-robots-tag"]
    for wrong in ("wrong-code", "%00", "é", "a" * 1_000):
        assert web.get(f"/api/buildings/{wrong}").status_code == 404
    assert web.get("/api/health").json() == {"ok": True, "database": True}


def test_the_command_adds_a_building(db, capsys, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    db.commit()
    setup_building.main(["--name", "Our house", "--label", "real building", "--litres", "10000", "--depth", "6", "--flats", "10"])
    code = capsys.readouterr().out.split("/building/")[1].split()[0]
    assert database.find_building(db, code).name == "Our house"
