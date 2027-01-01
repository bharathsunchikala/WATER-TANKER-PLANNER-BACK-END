import hashlib
import secrets
from datetime import timedelta

from sqlalchemy import delete, func, select

from app.models.tables import (
    Apartment,
    Booking,
    Consumption,
    DemoSession,
    Device,
    Expenditure,
    Reading,
    Supplier,
    Tank,
    Tanker,
    User,
)
from app.utils.time import now, utc


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def seed(db, hours):
    db.execute(delete(DemoSession).where(DemoSession.expires_at <= now()))
    token, supplier_token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    apt = Apartment(tank=Tank(device=Device()))
    session = DemoSession(
        token_hash=digest(token),
        supplier_hash=digest(supplier_token),
        expires_at=now() + timedelta(hours=hours),
        apartment=apt,
    )
    for name, price, minutes, reliability in [
        ("Supplier A", 150000, 180, 0.96),
        ("Supplier B", 120000, 600, 0.92),
        ("Supplier C", 170000, 120, 0.98),
    ]:
        apt.suppliers.append(
            Supplier(
                name=name,
                reliability=reliability,
                tanker=Tanker(price_paise=price, delivery_minutes=minutes),
            )
        )
    db.add(session)
    db.flush()
    db.add_all(User(apartment_id=apt.id, role=r) for r in ("caretaker", "admin", "supplier"))
    db.add(Reading(tank_id=apt.tank.id, available_litres=apt.tank.available_litres, source="seed"))
    return {
        "session_token": token,
        "supplier_token": supplier_token,
        "expires_at": utc(session.expires_at),
    }


def find_session(db, token, lock):
    if lock and db.get_bind().dialect.name == "sqlite":
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    query = select(DemoSession).where(
        DemoSession.token_hash == digest(token), DemoSession.expires_at > now()
    )
    return db.scalar(query.with_for_update() if lock else query)


def scoped(model, apt, **filters):
    return select(model).filter_by(apartment_id=apt.id, **filters)


def recent(db, apt, model, count=50):
    return db.scalars(scoped(model, apt).order_by(model.created_at.desc()).limit(count)).all()


def active_booking(db, apt):
    return db.scalar(scoped(Booking, apt, active=1))


def usage(db, apt, count=24):
    return db.scalars(
        scoped(Consumption, apt).order_by(Consumption.simulated_at.desc()).limit(count)
    ).all()[::-1]


def totals(db, apt):
    def total(model, field):
        return db.scalar(select(func.coalesce(func.sum(field), 0)).where(model.apartment_id == apt.id))

    return {
        "consumed_litres": total(Consumption, Consumption.usage_litres),
        "expenditure_paise": total(Expenditure, Expenditure.price_paise),
        "deliveries": db.scalar(
            select(func.count()).select_from(Expenditure).where(Expenditure.apartment_id == apt.id)
        ),
    }
