from datetime import timedelta

from app.ml.predict import demand_curve
from app.models.tables import Consumption, Notification, Prediction, Reading
from app.repositories.demo import active_booking, recent, usage
from app.services.anomalies import assess
from app.services.bookings import accelerate, order
from app.services.errors import DemoError
from app.services.planning import plan
from app.utils.time import utc


def home(db, apt, models):
    tank = apt.tank
    booking = active_booking(db, apt)
    forecast, _ = plan(db, apt, models)
    return {
        "name": apt.name,
        "location": apt.location,
        "flats": apt.flats,
        "residents": apt.residents,
        "hourly_litres": apt.hourly_litres,
        "budget_paise": apt.budget_paise,
        "scenario": apt.scenario,
        "capacity_litres": tank.capacity_litres,
        "reserve_litres": tank.reserve_litres,
        "available_litres": tank.available_litres,
        "water_percentage": 100 * tank.available_litres / tank.capacity_litres,
        "forecast": forecast,
        "active_booking": order(booking) if booking else None,
        "notifications": [
            {"message": n.message, "created_at": utc(n.created_at)}
            for n in recent(db, apt, Notification, 10)
        ],
    }


def update(db, apt, models, settings, change):
    tank = apt.tank
    before = tank.available_litres
    action = change.scenario
    apt.mode = change.mode or apt.mode
    apt.residents = change.residents or apt.residents
    if action in ("summer", "high_demand", "leakage", "normal"):
        apt.scenario = action
    if action == "sensor_failure":
        tank.device.online = False
    elif action in ("manual", "normal", "low_water"):
        tank.device.online = True
        if action == "manual":
            tank.available_litres = change.available_litres
        if action == "low_water":
            tank.available_litres = 1600
    elif action == "municipal_supply":
        if before + change.supply_litres > tank.capacity_litres:
            raise DemoError("Supply would exceed tank capacity")
        tank.available_litres += change.supply_litres
    elif action == "tanker_delivery":
        accelerate(db, apt)
    consuming = action in ("consume", "summer", "high_demand", "leakage")
    if consuming:
        curve = demand_curve(models, apt, usage(db, apt), apt.mode)
        for demand in curve[: change.hours or 1]:
            amount = min(tank.available_litres, demand)
            tank.available_litres -= amount
            apt.simulated_at += timedelta(hours=1)
            db.add(Consumption(apartment_id=apt.id, usage_litres=amount, simulated_at=apt.simulated_at))
            db.add(Reading(tank_id=tank.id, source=action, available_litres=tank.available_litres))
            assessment = assess(db, apt, models, settings, consumption=True)
    else:
        if action not in ("sensor_failure", "tanker_delivery"):
            db.add(Reading(tank_id=tank.id, source=action, available_litres=tank.available_litres))
        assessment = assess(db, apt, models, settings, loss=before - tank.available_litres)
    result = home(db, apt, models)
    forecast = result["forecast"]
    db.add(
        Prediction(
            apartment_id=apt.id,
            model=forecast["model"],
            next_hour_litres=forecast["next_hour_litres"],
            next_24h_litres=forecast["next_24h_litres"],
        )
    )
    return {"home": result, "assessment": assessment}
