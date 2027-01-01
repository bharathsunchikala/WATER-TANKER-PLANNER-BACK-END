"""Tests for the public accuracy page and for readings from paper (SPEC.md, A1, A7, A8, H6)."""

import csv
import io

import pytest
from fastapi.testclient import TestClient

from app import database, readings
from app.accuracy import SavedForecast
from app.api import create_app
from app.settings import Settings
from tests.database_help import URL, add_building, needs_database
from tests.histories import SMALL_SUMP, after, arrived, booked, level, steady_history, tap

pytestmark = needs_database


def load(db, building, tmp_path, lines):
    readings.load_text(db, building, f"time,kind,feet,litres,private\n{lines}\n", after(24))


@pytest.fixture
def web(db):
    db.commit()
    return TestClient(create_app(Settings(database_url=URL), clock=lambda: after(0)))


def test_a1_only_real_buildings_with_their_label(db, web):
    building = add_building(db, name="Secret name", label="real home tank")
    database.save_events(db, building.id, [level(-24, 5), level(0, 4)])
    database.save_forecast(db, building.id, SavedForecast(after(-24), 8_333, 1_700, 2_000))
    db.commit()
    answer = web.get("/api/accuracy")
    [tank] = answer.json()["tanks"]
    assert tank["label"] == "real home tank"
    assert "Secret name" not in answer.text and building.code not in answer.text
    [day, two_days] = tank["live"]
    assert (day["hours"], day["count"], day["verdict"]) == (24, 1, "too_early")
    assert (two_days["hours"], two_days["count"]) == (48, 0)


def test_a1_the_demo_building_is_never_there(web):
    demo = {"demo": {"started": None, "added": [], "waiting": None}, "language": "en"}
    web.post("/api/try/message", json=demo | {"text": "4 feet"})
    assert web.get("/api/accuracy").json() == {"tanks": []}


def test_a1_a_tank_without_comparisons_is_shown_as_too_early(db, web):
    add_building(db)
    db.commit()
    [tank] = web.get("/api/accuracy").json()["tanks"]
    assert [result["verdict"] for result in tank["live"]] == ["too_early", "too_early"]
    assert tank["replayed"] is None


def test_the_page_works_without_a_database():
    assert TestClient(create_app(Settings())).get("/api/accuracy").json() == {"tanks": []}


def test_h6_readings_go_out_and_come_back_the_same(db, tmp_path):
    events = [booked(-30), arrived(-1, 5_000), level(0, 4.5), tap(2)]
    first, second = add_building(db), add_building(db)
    database.save_events(db, first.id, events)
    file = tmp_path / "readings.csv"
    file.write_text(readings.export_text(db, first), encoding="utf-8")
    readings.load_text(db, second, readings.decode(file.read_bytes()), after(3))
    assert database.load_events(db, second.id) == events


def test_a8_paper_readings_are_replayed_and_labelled(db, web, tmp_path):
    building = add_building(db)
    paper = steady_history(SMALL_SUMP, 8_000, 2_000)
    rows = io.StringIO()
    writer = csv.writer(rows)
    writer.writerow(["time", "kind", "feet", "litres"])
    for event in paper:
        writer.writerow([event.time.strftime("%Y-%m-%d %H:%M"), event.kind, event.feet or "", event.litres or ""])
    file = tmp_path / "paper.csv"
    file.write_text(rows.getvalue(), encoding="utf-8")
    readings.load_text(db, building, file.read_text(encoding="utf-8"), after(0))
    db.commit()
    assert database.load_forecasts(db, building.id) == []
    assert len(database.load_forecasts(db, building.id, replayed=True)) == 2  # from the 5th of 6 readings on
    [tank] = web.get("/api/accuracy").json()["tanks"]
    assert tank["replayed"][0]["count"] == 1
    assert tank["live"][0]["count"] == 0


def test_a8_a_live_forecast_is_never_changed_by_a_paper_file(db, tmp_path):
    building = add_building(db)
    live = SavedForecast(after(0), 1, 2, 3)
    database.save_forecast(db, building.id, live)
    file = tmp_path / "paper.csv"
    file.write_text("time,kind,feet,litres\n" + "".join(f"2026-12-{day} 00:00,level,{6 - day * 0.2:.1f},\n" for day in range(10, 15)), encoding="utf-8")
    readings.load_text(db, building, file.read_text(encoding="utf-8"), after(0))
    assert database.load_forecasts(db, building.id) == [live]


def test_a8_only_readings_from_the_file_are_replayed(db, tmp_path):
    building = add_building(db)
    database.save_events(db, building.id, steady_history(SMALL_SUMP, 8_000, 2_000))
    load(db, building, tmp_path, "2026-12-14 06:00,level,4.5,,")
    assert [forecast.time for forecast in database.load_forecasts(db, building.id, replayed=True)] == [after(6)]


def test_a8_a_tanker_that_was_marked_as_private_is_not_added_again(db, tmp_path):
    building = add_building(db)
    load(db, building, tmp_path, "2026-12-13 08:00,arrived,,5000,")
    [tanker] = database.load_history(db, building.id)
    database.set_private(db, building.id, tanker["id"], True)
    load(db, building, tmp_path, "2026-12-13 08:00,arrived,,5000,\n2026-12-13 09:00,level,4,,")
    assert [event.kind for event in database.load_events(db, building.id)] == ["arrived", "level"]


@pytest.mark.parametrize(("word", "private"), [("yes", True), ("private", True), ("1", True), ("no", False), ("0", False), ("false", False), ("", False)])
def test_c4_the_private_column(db, tmp_path, word, private):
    building = add_building(db)
    load(db, building, tmp_path, f"2026-12-13 08:00,arrived,,5000,{word}")
    assert database.load_events(db, building.id)[0].private is private


def test_h6_a_file_from_powershell_can_be_read(db, tmp_path):
    building = add_building(db)
    file = tmp_path / "windows.csv"
    file.write_bytes("time,kind,feet,litres\r\n2026-12-13 08:00,level,4,\r\n".encode("utf-16"))
    readings.load_text(db, building, readings.decode(file.read_bytes()), after(0))
    assert len(database.load_events(db, building.id)) == 1


@pytest.mark.parametrize("line", ["2036-12-14 00:00,level,4,", "0001-01-01 00:00,level,4,", "2026-12-13,level,4,", "2026-12-14 00:01,level,4,", "2026-12-13 08:00,arrived,,5000,maybe", "2026-12-14 00:00,level,,", "2026-12-14 00:00,party,,", "someday,level,4,", "2026-12-14 00:00,level,9,", "2026-12-14 00:00,arrived,,3"])
def test_a8_a_wrong_line_stops_the_whole_file(db, tmp_path, line):
    building = add_building(db)
    file = tmp_path / "paper.csv"
    file.write_text(f"time,kind,feet,litres\n2026-12-13 00:00,level,4,\n{line}\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="line 3"):
        readings.load_text(db, building, file.read_text(encoding="utf-8"), after(0))
    assert database.load_events(db, building.id) == []


def test_a8_loading_the_same_file_twice_adds_nothing(db, tmp_path):
    building = add_building(db)
    file = tmp_path / "paper.csv"
    file.write_text("time,kind,feet,litres\n2026-12-13 00:00,level,4,\n", encoding="utf-8")
    readings.load_text(db, building, file.read_text(encoding="utf-8"), after(0))
    readings.load_text(db, building, file.read_text(encoding="utf-8"), after(0))
    assert len(database.load_events(db, building.id)) == 1
