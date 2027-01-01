import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.main import create_app
from app.ml.paths import ROOT
from app.models.tables import Apartment, Base, DemoSession, Quote
from app.utils.time import now

API = "/api/v1"
SIM = API + "/simulator/update"
HOME = API + "/home"
BOOK = API + "/bookings"
READ = API + "/readings"
REC = API + "/recommendations"
KEY = {"Idempotency-Key": "one-request"}


def new(client):
    response = client.post(API + "/demo/session")
    assert response.status_code == 201
    return response.json()


def auth(tokens):
    return {"Authorization": "Bearer " + tokens["session_token"]}


@pytest.fixture
def client(tmp_path):
    api = create_app(Settings(url="sqlite:///" + (tmp_path / "nested" / "test.db").as_posix()))
    with TestClient(api) as c:
        tokens = new(c)
        c.headers.update(auth(tokens))
        c.supplier = {"X-Supplier-Token": tokens["supplier_token"]}
        yield c


def quote(c):
    offer = c.post(REC).json()
    assert offer["decision"] == "offer"
    return {"quote_id": offer["recommended_quote_id"], "confirmed": True}


def book(c):
    result = c.post(BOOK, json=quote(c), headers=KEY)
    assert result.status_code == 200
    return BOOK + "/" + result.json()["booking_id"]


def change(c, url, status, headers=None):
    return c.patch(url + "/status", json={"status": status}, headers=headers or c.supplier)


def test_database_contract_and_health(client):
    tables = inspect(client.app.state.engine).get_table_names()
    assert set(Base.metadata.tables).issubset(tables)
    assert client.get(API + "/health").json() == {"ok": True}
    assert client.get("/api/health").json()["ok"]
    assert client.get("/docs").status_code == 200
    spec = client.get(API + "/openapi.json").json()
    assert spec == json.loads((ROOT / "docs/openapi.v1.json").read_text(encoding="utf-8"))
    assert sum(map(len, spec["paths"].values())) == 17
    assert client.get(API + "/ml/metrics").json()["synthetic"]
    assert client.get(HOME).headers["cache-control"] == "no-store"
    cors = client.options(
        BOOK, headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"}
    )
    assert cors.headers["access-control-allow-origin"] == "http://localhost:5173"
    preflight = client.options(
        BOOK + "/abc/status",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "Authorization,Content-Type,X-Supplier-Token,Idempotency-Key",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_spa_routes_and_cached_policy(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<title>JalMitra</title>", encoding="utf-8")
    monkeypatch.setattr("app.api.WEBSITE", tmp_path)
    with TestClient(create_app(Settings(url="sqlite:///:memory:"))) as c:
        first = c.get("/")
        assert first.status_code == 200
        policy = first.headers["content-security-policy"]
        assert "style-src-elem 'self'" in policy
        cached = c.get("/", headers={"If-None-Match": first.headers["etag"]})
        assert cached.status_code == 304
        assert cached.headers["content-security-policy"] == policy
        for path in ("book", "track", "history", "voice", "sim", "explore", "about"):
            assert c.get("/" + path).text == first.text
        assert c.get(API + "/missing").status_code == 404


def test_seed_and_forecast(client):
    h = client.get(HOME).json()
    assert (h["name"], h["capacity_litres"], h["water_percentage"]) == ("Demo Heights", 20000, 25)
    assert h["forecast"]["hours_to_reserve"] == 8
    assert h["forecast"]["next_24h_litres"] == 12000
    p = client.get(API + "/predictions").json()
    assert p["mode"] == "ml" and len(set(p["hourly_litres"])) > 1
    assert p["next_hour_litres"] == p["hourly_litres"][0]
    assert p["next_24h_litres"] == sum(p["hourly_litres"])
    assert 0 < p["hours_to_reserve"] < 24
    client.post(SIM, json={"scenario": "normal", "mode": "ml"})
    assert client.post(REC).json()["forecast"] == p


def test_ranking(client):
    assert len(client.get(API + "/suppliers").json()) == 3
    result = client.post(REC).json()
    a, c, b = result["suppliers"]
    assert result["recommended_quote_id"] == a["quote_id"]
    assert (a["name"], a["price_paise"]) == ("Supplier A", 150000)
    assert c["name"] == "Supplier C" and c["quote_id"]
    assert b["reasons"] == ["arrives after reserve"] and not b["quote_id"]
    client.post(READ, json={"available_litres": 19500})
    assert client.post(REC).json()["decision"] == "wait"
    client.post(SIM, json={"scenario": "low_water"})
    assert client.post(REC).json()["decision"] == "needs_help"


def test_filtering(client):
    with Session(client.app.state.engine) as db, db.begin():
        apt = db.scalar(select(Apartment))
        apt.suppliers[0].suitable = False
        apt.suppliers[1].reliability = 0.4
        apt.budget_paise = 160000
    result = client.post(REC).json()
    assert result["decision"] == "needs_help"
    reasons = [s["reasons"] for s in result["suppliers"]]
    assert all(reasons)


def test_expired_quote_and_expired_session(client):
    body = quote(client)
    with Session(client.app.state.engine) as db, db.begin():
        db.get(Quote, body["quote_id"]).expires_at = now() - timedelta(minutes=1)
    assert client.post(BOOK, json=body, headers=KEY).status_code == 409
    with Session(client.app.state.engine) as db, db.begin():
        db.scalar(select(DemoSession)).expires_at = now() - timedelta(minutes=1)
    assert client.get(HOME).status_code == 401
    new(client)
    with Session(client.app.state.engine) as db:
        assert not db.get(Quote, body["quote_id"])


def test_idempotency_and_concurrency(client):
    one, two = quote(client), quote(client)
    assert client.post(BOOK, json=one | {"confirmed": False}, headers=KEY).status_code == 422
    assert client.post(BOOK, json=one | {"price_paise": 1}, headers=KEY).status_code == 422
    assert client.post(BOOK, json=one).status_code == 422
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda _: client.post(BOOK, json=one, headers=KEY), range(3)))
    assert all(r.status_code == 200 and r.json() == results[0].json() for r in results)
    assert client.post(BOOK, json=two, headers=KEY).status_code == 409
    assert client.post(BOOK, json=two, headers={"Idempotency-Key": "different"}).status_code == 409
    assert len(client.get(BOOK).json()) == 1
    assert client.post(REC).json()["decision"] == "wait"


def test_stale_quote(client):
    body = quote(client)
    client.post(SIM, json={"scenario": "sensor_failure"})
    assert client.post(BOOK, json=body, headers=KEY).status_code == 409
    assert client.post(REC).json()["decision"] == "needs_help"
    client.post(READ, json={"available_litres": 1500})
    assert client.post(BOOK, json=body, headers=KEY).status_code == 409


def test_rejection(client):
    url = book(client)
    assert change(client, url, "delivered").status_code == 409
    assert change(client, url, "accepted", {"X-Supplier-Token": "wrong"}).status_code == 403
    assert change(client, url, "rejected").status_code == 200
    assert change(client, url, "accepted").status_code == 409
    assert client.post(REC).json()["suppliers"][0]["name"] == "Supplier C"


@pytest.mark.parametrize("fast", [True, False])
def test_delivery_once(client, fast):
    url = book(client)
    assert change(client, url, "accepted").status_code == 200
    if fast:
        data = {"scenario": "tanker_delivery"}
        assert client.post(SIM, json=data).status_code == 403
        assert client.post(SIM, json=data, headers=client.supplier).status_code == 200
        assert client.post(SIM, json=data, headers=client.supplier).status_code == 409
    else:
        assert change(client, url, "en_route").status_code == 200
        assert change(client, url, "delivered").status_code == 200
    assert change(client, url, "delivered").status_code == 409
    assert [h["status"] for h in client.get(url).json()["history"]] == [
        "pending",
        "accepted",
        "en_route",
        "delivered",
    ]
    h = client.get(HOME).json()
    assert h["available_litres"] == 10000 and not h["active_booking"]
    assert "delivered" in h["notifications"][0]["message"]
    report = client.get(API + "/analytics").json()
    assert report["expenditure_paise"] == 150000 and report["deliveries"] == 1


def test_atomic_overflow(client):
    url = book(client)
    change(client, url, "accepted")
    client.post(READ, json={"available_litres": 17000})
    result = client.post(SIM, json={"scenario": "tanker_delivery"}, headers=client.supplier)
    assert result.status_code == 409
    assert client.get(url).json()["status"] == "accepted"
    assert client.get(API + "/analytics").json()["expenditure_paise"] == 0
    assert client.get(HOME).json()["available_litres"] == 17000
    assert client.patch(url + "/status", json={"status": "cancelled"}).status_code == 200


def test_isolation_and_reset(client):
    body = quote(client)
    url = book(client)
    other = new(client)
    assert client.get(url, headers=auth(other)).status_code == 404
    assert client.post(BOOK, json=body, headers=auth(other) | KEY).status_code == 404
    assert (
        change(client, url, "accepted", {"X-Supplier-Token": other["supplier_token"]}).status_code == 403
    )
    client.post(READ, json={"available_litres": 10})
    assert client.get(HOME, headers=auth(other)).json()["available_litres"] == 5000
    new_tokens = client.post(API + "/demo/reset").json()
    assert client.get(HOME).status_code == 401
    assert client.get(HOME, headers=auth(other)).status_code == 200
    client.headers.update(auth(new_tokens))
    assert client.get(BOOK).json() == []
    assert client.get(HOME).json()["available_litres"] == 5000
    assert client.get(url).status_code == 404
    del client.headers["authorization"]
    assert client.get(HOME).status_code == 401


@pytest.mark.parametrize("value", [-1, 20001, 1.5, True, "500", None])
def test_invalid(client, value):
    assert client.post(READ, json={"available_litres": value}).status_code == 422


def test_sensor_and_anomalies(client):
    def simulate(scenario, **kwargs):
        return client.post(SIM, json=dict(scenario=scenario, **kwargs))

    assert simulate("manual").status_code == 422
    assert simulate("municipal_supply", supply_litres=18000).status_code == 409
    assert simulate("consume", hours=2).json()["home"]["available_litres"] == 4000
    assert simulate("municipal_supply", supply_litres=2000).json()["home"]["available_litres"] == 6000
    assert simulate("summer").json()["home"]["forecast"]["next_hour_litres"] == 680
    assert simulate("high_demand").json()["assessment"]["anomaly"]
    leak = simulate("leakage").json()
    assert "Possible leakage" in leak["assessment"]["explanation"]
    assert 0 < leak["assessment"]["score"] <= 1
    assert simulate("consume", hours=24).json()["home"]["available_litres"] == 0
    assert client.get(API + "/analytics").json()["consumed_litres"] == 7000
    assert client.get(API + "/anomalies").json()


def test_night_and_statistical_alerts(client):
    with Session(client.app.state.engine) as db, db.begin():
        db.scalar(select(Apartment)).simulated_at = datetime(2026, 1, 1, 18, 30)  # midnight IST
    result = client.post(SIM, json={"scenario": "consume", "hours": 6}).json()
    assert "overnight" in result["assessment"]["explanation"]
    result = client.post(SIM, json={"scenario": "summer"}).json()
    assert "statistical threshold" in result["assessment"]["explanation"]
    result = client.post(READ, json={"available_litres": 0}).json()
    assert "Sudden water loss" in result["assessment"]["explanation"]


@pytest.mark.parametrize(
    "phrase,intent,lang",
    [
        ("book a 5,000 litre water tanker urgently", "book_tanker", "en"),
        ("సంపులో పావు వంతు నీళ్లు ఉన్నాయి", "report_water_level", "te"),
        ("ట్యాంకర్ బుక్ చేయండి", "book_tanker", "te"),
        ("टैंकर बुक करो", "book_tanker", "hi"),
        ("tanker book karo", "book_tanker", "hi"),
        ("నీళ్లు ఎంత ఉన్నాయి?", "check_water_level", "te"),
        ("how many hours left", "check_remaining_time", "en"),
        ("टंकी आधी भरी है", "report_water_level", "hi"),
        ("compare prices", "compare_prices", "en"),
        ("track my order", "track_booking", "en"),
        ("cancel my booking", "cancel_request", "en"),
        ("water usage", "check_consumption", "en"),
        ("pipe leaking", "report_leakage", "en"),
        ("order pizza", "unknown", "en"),
        ("do not book a tanker", "unknown", "en"),
        ("zxqv 32489", "unknown", "en"),
    ],
)
def test_intents(client, phrase, intent, lang):
    result = client.post(API + "/nlp/interpret", json={"text": phrase}).json()
    assert result["intent"] == intent
    assert result["entities"]["language"] == lang
    if "5,000" in phrase:
        assert result["entities"]["quantity_litres"] == 5000
        assert result["entities"]["urgency"] == "urgent"
    if "పావు" in phrase:
        assert result["entities"]["water_percentage"] == 25
    if "आधी" in phrase:
        assert result["entities"]["water_percentage"] == 50
    assert result["localized_response"] and 0 <= result["confidence"] <= 1
    assert client.get(BOOK).json() == []


@pytest.mark.anyio
async def test_httpx_transport():
    api = create_app(Settings(url="sqlite:///:memory:"))
    async with (
        api.router.lifespan_context(api),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=api), base_url="http://local") as c,
    ):
        assert (await c.get(API + "/health")).status_code == 200
