"""Tests for the committee's pages (SPEC.md, S7, S4, C1 to C4)."""

import pytest
from fastapi.testclient import TestClient

from app import database, set_login
from app.api import create_app
from app.passwords import hash_password, password_is_right
from app.settings import Settings
from tests.database_help import URL, add_building, needs_database
from tests.histories import after, arrived, level

PASSWORD = "a long password"


# S7: passwords


def test_s7_only_a_hash_is_kept():
    stored = hash_password(PASSWORD)
    assert PASSWORD not in stored
    assert hash_password(PASSWORD) != stored  # salted: the same password looks different each time
    assert password_is_right(PASSWORD, stored)
    assert not password_is_right("wrong", stored)
    assert not password_is_right(PASSWORD, None)


# The pages


@pytest.fixture
def building(db):
    building = add_building(db)
    database.set_login(db, building.id, "house", hash_password(PASSWORD))
    database.save_events(db, building.id, [level(-48, 2), arrived(-24, 5_000), level(-23, 4)])
    db.commit()
    return building


@pytest.fixture
def web(building):
    return TestClient(create_app(Settings(database_url=URL), clock=lambda: after(0)), base_url="https://testserver")


def log_in(web, login="house", password=PASSWORD):
    return web.post("/api/login", json={"login": login, "password": password})


@needs_database
def test_s7_the_pages_need_a_login(web):
    assert web.get("/api/admin").status_code == 401
    assert web.put("/api/admin/prices", json={}).status_code == 401
    assert web.post("/api/admin/people", json={}).status_code == 401
    assert web.delete("/api/admin/people/1").status_code == 401
    assert web.put("/api/admin/tankers/1", json={"private": True}).status_code == 401


@needs_database
@pytest.mark.parametrize(("login", "password"), [("house", "wrong"), ("nobody", PASSWORD), ("", ""), ("house", "")])
def test_s7_a_wrong_login(web, login, password):
    assert log_in(web, login, password).status_code == 401
    assert web.get("/api/admin").status_code == 401


@needs_database
def test_s7_login_and_logout(web):
    answer = log_in(web)
    cookie = answer.headers["set-cookie"].lower()
    assert answer.status_code == 200
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie
    assert web.get("/api/admin").status_code == 200
    web.post("/api/logout")
    assert web.get("/api/admin").status_code == 401


@needs_database
def test_s7_the_cookie_itself_is_not_in_the_database(web, db):
    log_in(web)
    [(stored,)] = db.execute("SELECT token_hash FROM sessions").fetchall()
    assert stored not in web.cookies.values()


@needs_database
def test_s7_after_logout_an_old_cookie_does_not_work(web):
    log_in(web)
    old = dict(web.cookies)
    web.post("/api/logout")
    web.cookies.update(old)
    assert web.get("/api/admin").status_code == 401


@needs_database
def test_s7_a_new_password_ends_old_logins(web, db, building):
    log_in(web)
    database.set_login(db, building.id, "house", hash_password("another password"))
    db.commit()
    assert web.get("/api/admin").status_code == 401


@needs_database
def test_guessing_passwords_is_slowed_down(web):
    assert [log_in(web, password=str(n)).status_code for n in range(11)] == [401] * 10 + [429]
    assert log_in(web).status_code == 429


@needs_database
def test_the_history_is_newest_first(web):
    log_in(web)
    history = web.get("/api/admin").json()["history"]
    assert [event["kind"] for event in history] == ["level", "arrived", "level"]
    assert history[0]["feet"] == 4


@needs_database
def test_c4_a_tanker_can_be_marked_as_private(web):
    log_in(web)
    tanker = web.get("/api/admin").json()["history"][1]
    assert (tanker["litres"], tanker["private"]) == (5_000, False)
    assert web.put(f"/api/admin/tankers/{tanker['id']}", json={"private": True}).status_code == 200
    assert web.get("/api/admin").json()["history"][1]["private"]


@needs_database
def test_c4_old_tankers_stay_in_the_log(web, db, building):
    database.save_events(db, building.id, [level(-n / 100, 3) for n in range(600)])
    db.commit()
    log_in(web)
    history = web.get("/api/admin").json()["history"]
    assert any(event["kind"] == "arrived" for event in history)
    assert 500 <= len(history) < 600


@needs_database
def test_c4_only_tankers_of_this_building_can_change(web, db):
    other = add_building(db)
    database.save_events(db, other.id, [arrived(0, 5_000)])
    [(foreign,)] = db.execute("SELECT id FROM events WHERE building_id = %s", (other.id,)).fetchall()
    [(a_level, *_)] = db.execute("SELECT id FROM events WHERE kind = 'level' LIMIT 1").fetchall()
    db.commit()
    log_in(web)
    for event_id in (foreign, a_level, 999_999):
        assert web.put(f"/api/admin/tankers/{event_id}", json={"private": True}).status_code == 404


@needs_database
def test_c1_c2_c3_costs_and_prices(web):
    log_in(web)
    costs = web.get("/api/admin").json()["costs"]
    assert costs["prices"] == {"board_5000": 500, "board_10000": 1_000, "private_5000": None, "private_10000": None}
    [month] = costs["months"]
    assert (month["month"], month["tankers"], month["litres"]) == ("2026-12", 1, 5_000)
    assert (month["total"], month["per_flat"], month["if_all_board"], month["if_all_private"]) == (500, 50, 500, None)

    prices = {"board_5000": 600, "board_10000": 1_100, "private_5000": 1_500, "private_10000": 2_800}
    assert web.put("/api/admin/prices", json=prices).status_code == 200
    [month] = web.get("/api/admin").json()["costs"]["months"]
    assert (month["total"], month["if_all_private"]) == (600, 1_500)


@needs_database
@pytest.mark.parametrize("bad", [{"board_5000": -1}, {"private_5000": 1_000}, {"board_10000": 1e9}, {"board_5000": None}])
def test_c1_impossible_prices_are_refused(web, bad):
    log_in(web)
    prices = {"board_5000": 600, "board_10000": 1_100, "private_5000": None, "private_10000": None}
    assert web.put("/api/admin/prices", json=prices | bad).status_code == 422


@needs_database
def test_w3_the_committee_adds_people(web):
    log_in(web)
    answer = web.post("/api/admin/people", json={"name": "Ravi", "role": "watchman", "language": "te", "email": ""})
    assert answer.status_code == 200
    [person] = web.get("/api/admin").json()["people"]
    assert (person["name"], person["role"], person["language"], person["joined"]) == ("Ravi", "watchman", "te", False)
    assert len(person["join_code"]) == 10


@needs_database
@pytest.mark.parametrize("bad", [{"name": ""}, {"role": "king"}, {"language": "fr"}, {"email": "no-at-sign"}, {"email": "a@b.c\nBcc: x@y.z"}, {"email": "a@x..y"}, {"email": "=?utf-8?q?=0abcc?=@x.y"}])
def test_people_need_sensible_values(web, bad):
    log_in(web)
    person = {"name": "Ravi", "role": "committee", "language": "en", "email": "ravi@example.com"}
    assert web.post("/api/admin/people", json=person | bad).status_code == 422


@needs_database
def test_s4_the_committee_deletes_a_person(web, db, building):
    person = database.add_person(db, building.id, "Ravi", "watchman", "en")
    stranger = database.add_person(db, add_building(db).id, "Other", "watchman", "en")
    db.commit()
    log_in(web)
    assert web.delete(f"/api/admin/people/{person.id}").status_code == 200
    web.delete(f"/api/admin/people/{stranger.id}")
    assert web.get("/api/admin").json()["people"] == []
    assert len(database.load_people(db, stranger.building_id)) == 1


@needs_database
def test_s3_the_whatsapp_id_is_not_shown(web, db, building):
    person = database.add_person(db, building.id, "Ravi", "watchman", "en")
    database.join(db, person.join_code, "IN.123456")
    db.commit()
    log_in(web)
    answer = web.get("/api/admin")
    assert answer.json()["people"][0]["joined"]
    assert "IN.123456" not in answer.text


@needs_database
def test_s7_the_login_is_made_with_a_command(db, building, monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setattr("getpass.getpass", lambda prompt: "a brand new password")
    set_login.main([building.code, "newname"])
    db.rollback()
    found = database.find_login(db, "newname")
    assert password_is_right("a brand new password", found.password_hash)
    assert "brand new" not in capsys.readouterr().out


@needs_database
def test_s7_the_command_refuses_a_short_password(db, building, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setattr("getpass.getpass", lambda prompt: "short")
    with pytest.raises(SystemExit):
        set_login.main([building.code, "newname"])
