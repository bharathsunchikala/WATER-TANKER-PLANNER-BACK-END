"""Two fixed years of synthetic Hyderabad apartment measurements in local time."""

import numpy as np
import pandas as pd

from app.ml.paths import DATA, SEED, WATER

PROFILE = np.array(
    [
        0.38,
        0.28,
        0.24,
        0.23,
        0.30,
        0.66,
        1.46,
        1.95,
        1.82,
        1.45,
        1.04,
        0.91,
        1.20,
        1.23,
        0.88,
        0.75,
        0.81,
        1.05,
        1.40,
        1.72,
        1.62,
        1.25,
        0.86,
        0.54,
    ]
)


def generate():
    rng = np.random.default_rng(SEED)
    level, previous, leak_left = 14000, None, 0
    rows = []
    for t in pd.date_range("2024-01-01", "2026-01-01", freq="h", inclusive="left", tz="Asia/Kolkata"):
        h, m, weekend = t.hour, t.month, t.weekday() >= 5
        season = "summer" if 3 <= m <= 6 else ("monsoon" if 7 <= m <= 10 else "winter")
        if h == 0:
            residents = int(rng.integers(155, 216))
            day_temp = [25, 28, 32, 35, 37, 32, 28, 27, 28, 27, 25, 23][m - 1] + rng.normal(0, 1.6)
        temp = round(day_temp + 4 * np.cos((h - 15) * np.pi / 12) + rng.normal(0, 0.6), 1)
        demand = 475 * PROFILE[(h - int(weekend)) % 24] * residents / 200
        demand *= 1 + 0.012 * (temp - 27) + 0.08 * (season == "summer") + 0.06 * weekend
        if not leak_left and rng.random() < 0.002:
            leak_left = int(rng.integers(3, 10))
        spike = rng.random() < 0.004
        usage = max(1, round(demand * rng.normal(1, 0.105) + 430 * bool(leak_left) + 850 * spike))
        municipal = (
            min(20000 - level, int(rng.integers(5500, 11000))) if h == 5 and rng.random() < 0.9 else 0
        )
        delivered = 5000 if level + municipal < 3500 else 0
        end = level + municipal + delivered - usage
        assert 0 <= end <= level + municipal + delivered <= 20000
        rows.append(
            (
                t.isoformat(),
                h,
                t.weekday(),
                m,
                int(weekend),
                temp,
                season,
                residents,
                previous,
                level,
                municipal,
                delivered,
                usage,
                end,
                int(leak_left > 0),
                int(spike),
            )
        )
        previous, level, leak_left = usage, end, max(0, leak_left - 1)
    return pd.DataFrame(
        rows,
        columns=[
            "timestamp",
            "hour",
            "day_of_week",
            "month",
            "weekend",
            "temperature_c",
            "season",
            "residents",
            "historical_litres",
            "starting_litres",
            "municipal_litres",
            "tanker_litres",
            "usage_litres",
            "tank_litres",
            "leakage_event",
            "spike",
        ],
    )


def main():
    DATA.mkdir(exist_ok=True)
    generate().to_csv(WATER, index=False, lineterminator="\n")


if __name__ == "__main__":
    main()
