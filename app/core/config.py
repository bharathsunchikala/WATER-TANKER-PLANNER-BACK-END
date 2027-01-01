import os
from dataclasses import dataclass

from dotenv import load_dotenv

from app.ml.paths import ROOT

load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    url: str = os.getenv("JALMITRA_DATABASE_URL", "sqlite:///data/jalmitra.sqlite3")
    origins: tuple = tuple(
        s.strip().rstrip("/")
        for s in os.getenv("JALMITRA_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if s.strip()
    )
    session_hours: int = int(os.getenv("JALMITRA_SESSION_HOURS", "12"))
    spike_factor: float = float(os.getenv("JALMITRA_SPIKE_FACTOR", "2"))
    sigma: float = float(os.getenv("JALMITRA_SIGMA", "3"))
    night_litres: int = int(os.getenv("JALMITRA_NIGHT_LITRES", "300"))
    loss_litres: int = int(os.getenv("JALMITRA_LOSS_LITRES", "1200"))

    def __post_init__(self):
        if not (
            1 <= self.session_hours <= 168
            and 1 < self.spike_factor <= 20
            and 0 < self.sigma <= 10
            and self.night_litres > 0
            and self.loss_litres > 0
        ):
            raise ValueError("Invalid JalMitra expiry or anomaly thresholds")
