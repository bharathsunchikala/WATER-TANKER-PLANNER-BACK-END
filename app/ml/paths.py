from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
WATER = DATA / "synthetic_hourly.csv"
INTENTS = DATA / "synthetic_intents.csv"
BUNDLE = DATA / "models.joblib"
METRICS = DATA / "metrics.json"
SEED = 42
