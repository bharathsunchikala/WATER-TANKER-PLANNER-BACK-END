from typing import Annotated

from fastapi import APIRouter, Header, Request
from sqlalchemy import func, select, text

from app.api_v1.dependencies import Current, Database
from app.models.tables import Anomaly, Booking
from app.repositories.demo import recent, scoped, seed, totals, usage
from app.schemas.v1 import (
    Alert,
    Analytics,
    Command,
    Forecast,
    Home,
    Interpretation,
    Metrics,
    Mode,
    ReadingIn,
    SessionOut,
    Simulation,
    Update,
)
from app.services.interpret import interpret
from app.services.planning import plan
from app.services.simulation import home, update
from app.utils.time import utc

router = APIRouter()


@router.get("/health")
def health(db: Database) -> dict[str, bool]:
    return {"ok": db.scalar(text("SELECT 1")) == 1}


@router.post("/demo/session", status_code=201)
def start_session(db: Database, request: Request) -> SessionOut:
    """Create a private, seeded apartment and two demo credentials."""
    return seed(db, request.app.state.settings.session_hours)


@router.post("/demo/reset")
def reset(c: Current) -> SessionOut:
    """Delete this visitor's apartment and rotate both credentials."""
    c.db.delete(c.session)
    c.db.flush()
    return seed(c.db, c.settings.session_hours)


@router.get("/home")
def dashboard(c: Current) -> Home:
    return home(c.db, c.apt, c.models)


@router.post("/readings")
def report(body: ReadingIn, c: Current) -> Update:
    return update(
        c.db,
        c.apt,
        c.models,
        c.settings,
        Simulation(scenario="manual", available_litres=body.available_litres),
    )


@router.post("/simulator/update")
def simulate(
    body: Simulation,
    c: Current,
    supplier_token: Annotated[
        str | None, Header(alias="X-Supplier-Token", description="Required for tanker_delivery only.")
    ] = None,
) -> Update:
    """Advance consumption by 1–24 hours or apply a single event."""
    if body.scenario == "tanker_delivery":
        c.require_supplier(supplier_token)
    return update(c.db, c.apt, c.models, c.settings, body)


@router.get("/predictions")
def predictions(c: Current, mode: Mode = "ml") -> Forecast:
    """Preview ML or the fixed demo rate without changing the planning mode."""
    return plan(c.db, c.apt, c.models, mode)[0]


@router.get("/analytics")
def analytics(c: Current) -> Analytics:
    db, apt = c.db, c.apt
    counts = db.execute(
        select(Booking.status, func.count())
        .where(Booking.apartment_id == apt.id)
        .group_by(Booking.status)
    ).all()
    return totals(db, apt) | {
        "consumption": [
            {"simulated_at": utc(r.simulated_at), "usage_litres": r.usage_litres}
            for r in usage(db, apt, 168)
        ],
        "bookings_by_status": dict(counts),
        "anomalies": db.scalar(select(func.count()).select_from(scoped(Anomaly, apt).subquery())),
    }


@router.get("/anomalies")
def alerts(c: Current) -> list[Alert]:
    return [
        {
            "anomaly": True,
            "severity": a.severity,
            "score": a.score,
            "explanation": a.explanation,
            "recommended_action": a.recommended_action,
            "created_at": utc(a.created_at),
        }
        for a in recent(c.db, c.apt, Anomaly)
    ]


@router.post("/nlp/interpret")
def understand(body: Command, c: Current) -> Interpretation:
    """Advisory text only. Never writes a reading or places an order."""
    return interpret(c.models, body)


@router.get("/ml/metrics")
def metrics(request: Request) -> Metrics:
    return request.app.state.models["metrics"]
