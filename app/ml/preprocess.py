import numpy as np
import pandas as pd

from app.ml.paths import WATER


def features(hour, day, month, temperature, residents, lag1, lag24, mean6, mean24):
    """Identical vector layout for batch training and scalar recursive inference."""
    return np.stack(
        [
            hour,
            day,
            month,
            day >= 5,
            temperature,
            residents,
            (month >= 3) & (month <= 6),
            (month >= 7) & (month <= 10),
            np.sin(hour * np.pi / 12),
            np.cos(hour * np.pi / 12),
            lag1,
            lag24,
            mean6,
            mean24,
        ],
        axis=-1,
    ).astype(float)


def prepare(path=WATER):
    data = pd.read_csv(path, parse_dates=["timestamp"])
    if not data.timestamp.diff().iloc[1:].eq(pd.Timedelta(hours=1)).all():
        raise ValueError("Expected consecutive hourly records")
    target = data.usage_litres
    past = target.shift(1)
    x = features(
        data.hour,
        data.day_of_week,
        data.month,
        data.temperature_c,
        data.residents,
        past,
        target.shift(24),
        past.rolling(6).mean(),
        past.rolling(24).mean(),
    )
    return x[24:], target.to_numpy()[24:]


def split(x, y):
    a, b = int(0.7 * len(y)), int(0.85 * len(y))
    return (x[:a], y[:a]), (x[a:b], y[a:b]), (x[b:], y[b:])
