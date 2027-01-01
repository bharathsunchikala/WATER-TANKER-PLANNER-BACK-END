from datetime import timedelta

import numpy as np

from app.ml.preprocess import features
from app.utils.time import IST, utc


def demand_curve(bundle, apt, history, mode):
    """Predict 24 hours recursively. No future tank levels or inflows are available."""
    base = apt.hourly_litres * apt.residents / 200
    factor = {"summer": 1.36, "high_demand": 2}.get(apt.scenario, 1)
    loss = 450 if apt.scenario == "leakage" else 0
    past = ([base] * 24 + [row.usage_litres for row in history])[-24:]
    result = []
    for i in range(24):
        demand = base
        if mode == "ml":
            t = utc(apt.simulated_at).astimezone(IST) + timedelta(hours=i)
            temp = [25, 28, 32, 35, 37, 32, 28, 27, 28, 27, 25, 23][t.month - 1]
            temp += 4 * np.cos((t.hour - 15) * np.pi / 12)
            x = features(
                t.hour,
                t.weekday(),
                t.month,
                temp,
                apt.residents,
                past[-1],
                past[-24],
                np.mean(past[-6:]),
                np.mean(past[-24:]),
            )
            demand = bundle["model"].predict(x[None, :])[0]
        value = max(1, round(float(demand) * factor + loss))
        result.append(value)
        past.append(value)
    return result


def deplete(litres, curve):
    """Repeat the projected day beyond 24h and interpolate the crossing hour."""
    days, remaining = divmod(max(0, litres), sum(curve))
    for i, amount in enumerate(curve):
        if remaining <= amount:
            return 24 * days + i + remaining / amount
        remaining -= amount


def predict(bundle, apt, history, mode):
    curve = demand_curve(bundle, apt, history, mode)
    tank = apt.tank
    start = utc(apt.simulated_at)
    reserve = deplete(tank.available_litres - tank.reserve_litres, curve)
    empty = deplete(tank.available_litres, curve)
    return {
        "mode": mode,
        "model": bundle["name"] if mode == "ml" else "fixed_rate",
        "hourly_litres": curve,
        "next_hour_litres": curve[0],
        "next_24h_litres": sum(curve),
        "hours_to_reserve": reserve,
        "reserve_at": start + timedelta(hours=reserve),
        "shortage_at": start + timedelta(hours=empty),
        "simulated_at": start,
        "sensor_online": tank.device.online,
        "book_by": None,
    }
