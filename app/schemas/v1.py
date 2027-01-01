from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Mode = Literal["demo", "ml"]
Lang = Literal["en", "te", "hi"]
Status = Literal["pending", "accepted", "en_route", "delivered", "rejected", "cancelled"]
Identifier = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class SessionOut(BaseModel):
    session_token: str
    supplier_token: str
    expires_at: datetime


class ReadingIn(Input):
    available_litres: int = Field(ge=0, le=20000)


class Simulation(Input):
    scenario: Literal[
        "manual",
        "normal",
        "consume",
        "summer",
        "low_water",
        "leakage",
        "municipal_supply",
        "tanker_delivery",
        "sensor_failure",
        "high_demand",
    ]
    available_litres: int | None = Field(default=None, ge=0, le=20000)
    supply_litres: int | None = Field(default=None, gt=0, le=20000)
    hours: int | None = Field(default=None, ge=1, le=24)
    residents: int | None = Field(default=None, ge=1, le=500)
    mode: Mode | None = None

    @model_validator(mode="after")
    def validate_parameters(self):
        if (self.scenario == "manual") != (self.available_litres is not None):
            raise ValueError("Only manual requires available_litres")
        if (self.scenario == "municipal_supply") != (self.supply_litres is not None):
            raise ValueError("Only municipal_supply requires supply_litres")
        if self.hours is not None and self.scenario not in (
            "consume",
            "summer",
            "leakage",
            "high_demand",
        ):
            raise ValueError("hours applies only to consumption scenarios")
        if self.scenario == "tanker_delivery" and (self.residents or self.mode):
            raise ValueError("Delivery cannot update settings")
        return self


class Confirm(Input):
    quote_id: Identifier
    confirmed: bool = Field(json_schema_extra={"const": True})

    @model_validator(mode="after")
    def explicit(self):
        if not self.confirmed:
            raise ValueError("Explicit confirmation required")
        return self


class Transition(Input):
    status: Literal["accepted", "en_route", "delivered", "rejected", "cancelled"]


class Command(Input):
    text: str = Field(min_length=1, max_length=300)
    language: Lang | None = None


class Entities(BaseModel):
    language: Lang
    quantity_litres: int | None
    water_percentage: int | None
    urgency: Literal["urgent", "normal"]


class Interpretation(BaseModel):
    intent: Literal[
        "book_tanker",
        "check_water_level",
        "check_remaining_time",
        "compare_prices",
        "track_booking",
        "report_water_level",
        "cancel_request",
        "check_consumption",
        "report_leakage",
        "unknown",
    ]
    confidence: float
    entities: Entities
    suggested_action: str
    localized_response: str


class Forecast(BaseModel):
    mode: Mode
    model: str
    hourly_litres: list[int]
    next_hour_litres: int
    next_24h_litres: int
    hours_to_reserve: float
    reserve_at: datetime
    shortage_at: datetime
    book_by: datetime | None
    simulated_at: datetime
    sensor_online: bool


class Vendor(BaseModel):
    supplier_id: str
    name: str
    available: bool
    suitable: bool
    reliability: float
    litres: int
    price_paise: int
    delivery_minutes: int


class Option(Vendor):
    reasons: list[str]
    quote_id: str | None = None
    expires_at: datetime | None = None


class Recommendation(BaseModel):
    decision: Literal["offer", "wait", "needs_help"]
    explanation: str
    forecast: Forecast
    recommended_quote_id: str | None
    suppliers: list[Option]


class Change(BaseModel):
    status: Status
    changed_at: datetime


class Order(BaseModel):
    booking_id: str
    quote_id: str
    supplier_id: str
    litres: int
    price_paise: int
    status: Status
    created_at: datetime
    history: list[Change]


class Alert(BaseModel):
    anomaly: bool
    severity: Literal["none", "medium", "high"]
    score: float
    explanation: str
    recommended_action: str
    created_at: datetime


class Message(BaseModel):
    message: str
    created_at: datetime


class Home(BaseModel):
    name: str
    location: str
    flats: int
    residents: int
    budget_paise: int
    hourly_litres: int
    available_litres: int
    capacity_litres: int
    reserve_litres: int
    water_percentage: float
    scenario: str
    forecast: Forecast
    active_booking: Order | None
    notifications: list[Message]


class Update(BaseModel):
    home: Home
    assessment: Alert


class Point(BaseModel):
    simulated_at: datetime
    usage_litres: int


class Analytics(BaseModel):
    consumed_litres: int
    expenditure_paise: int
    deliveries: int
    consumption: list[Point]
    bookings_by_status: dict[str, int]
    anomalies: int


class Scores(BaseModel):
    mae_litres: float
    rmse_litres: float
    r2: float


class LanguageScores(BaseModel):
    train_count: int
    test_count: int
    rules_accuracy: float
    classifier_accuracy: float


class Error(BaseModel):
    detail: str


class Metrics(BaseModel):
    synthetic: bool
    selected_model: str
    sample_counts: dict[str, int]
    validation: dict[str, Scores]
    test: Scores
    nlp: LanguageScores
