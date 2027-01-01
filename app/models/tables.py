from datetime import datetime
from uuid import uuid4

from sqlalchemy import CheckConstraint as Check
from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, relationship
from sqlalchemy.orm import mapped_column as column

from app.utils.time import now


class Base(DeclarativeBase):
    id: Mapped[str] = column(String(32), primary_key=True, default=lambda: uuid4().hex)


class DemoSession(Base):
    __tablename__ = "demo_sessions"
    token_hash: Mapped[str] = column(String(64), unique=True)
    supplier_hash: Mapped[str] = column(String(64))
    expires_at: Mapped[datetime] = column(index=True)
    apartment: Mapped["Apartment"] = relationship(passive_deletes="all")


class Apartment(Base):
    __tablename__ = "apartments"
    session_id: Mapped[str] = column(ForeignKey("demo_sessions.id", ondelete="CASCADE"), unique=True)
    name: Mapped[str] = column(default="Demo Heights")
    location: Mapped[str] = column(default="Madhapur, Hyderabad")
    flats: Mapped[int] = column(default=50)
    residents: Mapped[int] = column(default=200)
    budget_paise: Mapped[int] = column(default=180000)
    hourly_litres: Mapped[int] = column(default=500)
    mode: Mapped[str] = column(default="demo")
    scenario: Mapped[str] = column(default="normal")
    simulated_at: Mapped[datetime] = column(default=now)
    tank: Mapped["Tank"] = relationship(passive_deletes="all")
    suppliers: Mapped[list["Supplier"]] = relationship(passive_deletes="all", order_by="Supplier.name")
    __table_args__ = (
        Check("flats > 0 AND residents > 0 AND budget_paise >= 0 AND hourly_litres > 0"),
        Check("mode in ('demo','ml')"),
    )


class Scoped:
    apartment_id: Mapped[str] = column(ForeignKey("apartments.id", ondelete="CASCADE"), index=True)


class User(Scoped, Base):
    __tablename__ = "users"
    role: Mapped[str]
    __table_args__ = (
        Check("role in ('caretaker','supplier','admin')"),
        UniqueConstraint("apartment_id", "role"),
    )


class Tank(Scoped, Base):
    __tablename__ = "water_tanks"
    capacity_litres: Mapped[int] = column(default=20000)
    available_litres: Mapped[int] = column(default=5000)
    reserve_litres: Mapped[int] = column(default=1000)
    device: Mapped["Device"] = relationship(passive_deletes="all")
    __table_args__ = (
        UniqueConstraint("apartment_id"),
        Check("available_litres BETWEEN 0 AND capacity_litres"),
        Check("reserve_litres >= 0 AND reserve_litres < capacity_litres"),
    )


class Device(Base):
    __tablename__ = "iot_devices"
    tank_id: Mapped[str] = column(ForeignKey("water_tanks.id", ondelete="CASCADE"), unique=True)
    online: Mapped[bool] = column(default=True)


class Reading(Base):
    __tablename__ = "water_readings"
    tank_id: Mapped[str] = column(ForeignKey("water_tanks.id", ondelete="CASCADE"))
    available_litres: Mapped[int]
    source: Mapped[str]
    recorded_at: Mapped[datetime] = column(default=now)
    __table_args__ = (Check("available_litres >= 0"), Index("ix_reading_time", "tank_id", "recorded_at"))


class Consumption(Scoped, Base):
    __tablename__ = "water_consumption"
    usage_litres: Mapped[int]
    simulated_at: Mapped[datetime]
    __table_args__ = (Check("usage_litres >= 0"), UniqueConstraint("apartment_id", "simulated_at"))


class Supplier(Scoped, Base):
    __tablename__ = "tanker_suppliers"
    name: Mapped[str]
    available: Mapped[bool] = column(default=True)
    suitable: Mapped[bool] = column(default=True)
    reliability: Mapped[float]
    tanker: Mapped["Tanker"] = relationship(passive_deletes="all")
    __table_args__ = (UniqueConstraint("apartment_id", "name"), Check("reliability BETWEEN 0 AND 1"))


class Tanker(Base):
    __tablename__ = "tankers"
    supplier_id: Mapped[str] = column(ForeignKey("tanker_suppliers.id", ondelete="CASCADE"), unique=True)
    litres: Mapped[int] = column(default=5000)
    price_paise: Mapped[int]
    delivery_minutes: Mapped[int]
    __table_args__ = (Check("litres > 0 AND price_paise > 0 AND delivery_minutes > 0"),)


class Quote(Scoped, Base):
    __tablename__ = "price_quotes"
    tanker_id: Mapped[str] = column(ForeignKey("tankers.id", ondelete="CASCADE"))
    tanker: Mapped[Tanker] = relationship()
    price_paise: Mapped[int]
    expires_at: Mapped[datetime] = column(index=True)
    __table_args__ = (Check("price_paise > 0"),)


STATUSES = "status in ('pending','accepted','en_route','delivered','rejected','cancelled')"


class Booking(Scoped, Base):
    __tablename__ = "bookings"
    quote_id: Mapped[str] = column(ForeignKey("price_quotes.id", ondelete="CASCADE"), unique=True)
    quote: Mapped[Quote] = relationship()
    idempotency_key: Mapped[str] = column(String(100))
    status: Mapped[str] = column(default="pending")
    # NULL allows many completed orders. One non-null slot per apartment.
    active: Mapped[int | None] = column(default=1)
    created_at: Mapped[datetime] = column(default=now)
    history: Mapped[list["History"]] = relationship(order_by="History.changed_at", passive_deletes="all")
    __table_args__ = (
        UniqueConstraint("apartment_id", "idempotency_key"),
        UniqueConstraint("apartment_id", "active"),
        Check(STATUSES),
        Check(
            "(status IN ('pending','accepted','en_route') AND active IS NOT NULL AND active=1)"
            " OR (status IN ('delivered','rejected','cancelled') AND active IS NULL)"
        ),
    )


class History(Base):
    __tablename__ = "delivery_history"
    booking_id: Mapped[str] = column(ForeignKey("bookings.id", ondelete="CASCADE"), index=True)
    status: Mapped[str]
    changed_at: Mapped[datetime] = column(default=now)
    __table_args__ = (Check(STATUSES), UniqueConstraint("booking_id", "status"))


class Expenditure(Scoped, Base):
    __tablename__ = "expenditures"
    booking_id: Mapped[str] = column(ForeignKey("bookings.id", ondelete="CASCADE"), unique=True)
    price_paise: Mapped[int]
    created_at: Mapped[datetime] = column(default=now)
    __table_args__ = (Check("price_paise > 0"),)


class Notification(Scoped, Base):
    __tablename__ = "notifications"
    message: Mapped[str]
    created_at: Mapped[datetime] = column(default=now, index=True)


class Prediction(Scoped, Base):
    __tablename__ = "predictions"
    model: Mapped[str]
    next_hour_litres: Mapped[int]
    next_24h_litres: Mapped[int]
    created_at: Mapped[datetime] = column(default=now, index=True)
    __table_args__ = (Check("next_hour_litres >= 0 AND next_24h_litres >= 0"),)


class Anomaly(Scoped, Base):
    __tablename__ = "anomalies"
    severity: Mapped[str]
    score: Mapped[float]
    explanation: Mapped[str]
    recommended_action: Mapped[str]
    created_at: Mapped[datetime] = column(default=now, index=True)
    __table_args__ = (Check("score BETWEEN 0 AND 1"),)
