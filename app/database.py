"""Reads and writes the database, with plain SQL."""

import hashlib
import secrets
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import psycopg
from psycopg.rows import class_row, dict_row
from psycopg.types.json import Jsonb

from app.accuracy import SavedForecast
from app.alerts import LastAlert
from app.conversation import Waiting
from app.forecast import Event, Sump

SCHEMA = Path(__file__).with_name("schema.sql")


@dataclass(frozen=True)
class Building:
    id: int
    code: str
    name: str
    label: str
    full_litres: float
    full_depth_ft: float
    pump_limit_share: float
    flats: int
    board_price_5000: float
    board_price_10000: float
    private_price_5000: float | None
    private_price_10000: float | None
    login: str | None
    password_hash: str | None = field(repr=False)

    @property
    def sump(self):
        return Sump(self.full_litres, self.full_depth_ft, self.pump_limit_share)


@dataclass(frozen=True)
class Person:
    id: int
    building_id: int
    name: str
    role: str  # "watchman" or "committee"
    language: str
    email: str | None
    join_code: str | None
    whatsapp_id: str | None
    waiting: Waiting | None
    last_message_at: datetime | None

    def __post_init__(self):
        if isinstance(self.waiting, dict):  # as it comes from the database
            time = datetime.fromisoformat(self.waiting["time"])
            object.__setattr__(self, "waiting", Waiting(**(self.waiting | {"time": time})))


def connect(url, autocommit=False):
    """A connection. Used with `with`, it saves at the end, or undoes everything after an error."""
    return psycopg.connect(url, connect_timeout=5, autocommit=autocommit)


def create_tables(db):
    db.execute(SCHEMA.read_text(encoding="utf-8"))


def add_building(db, name, label, full_litres, full_depth_ft, flats, pump_limit_share=0.10):
    """The code in the private link is random, so nobody can guess it."""
    code = secrets.token_hex(16)
    db.execute(
        """
        INSERT INTO buildings (code, name, label, full_litres, full_depth_ft, pump_limit_share, flats)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (code, name, label, full_litres, full_depth_ft, pump_limit_share, flats),
    )
    return find_building(db, code)


def find_building(db, code):
    cursor = db.cursor(row_factory=class_row(Building))
    return cursor.execute("SELECT * FROM buildings WHERE code = %s", (code,)).fetchone()


def get_building(db, building_id):
    cursor = db.cursor(row_factory=class_row(Building))
    return cursor.execute("SELECT * FROM buildings WHERE id = %s", (building_id,)).fetchone()


def all_buildings(db):
    return db.cursor(row_factory=class_row(Building)).execute("SELECT * FROM buildings ORDER BY id").fetchall()


def save_events(db, building_id, events):
    with db.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO events (building_id, kind, time, feet, litres, private) VALUES (%s, %s, %s, %s, %s, %s)",
            [(building_id, event.kind, event.time, event.feet, event.litres, event.private) for event in events],
        )


def load_events(db, building_id):
    """The events of one building, oldest first."""
    cursor = db.cursor(row_factory=class_row(Event))
    query = "SELECT kind, time, feet, litres, private FROM events WHERE building_id = %s ORDER BY time, id"
    return cursor.execute(query, (building_id,)).fetchall()


def load_history(db, building_id, most=500):
    """The newest messages first, with their IDs, for the committee's page. Every tanker stays in the list (C4)."""
    query = """
        SELECT id, kind, time, feet, litres, private FROM (
            SELECT *, row_number() OVER (ORDER BY time DESC, id DESC) AS number FROM events WHERE building_id = %s
        ) AS numbered
        WHERE number <= %s OR kind = 'arrived' ORDER BY number
        """
    return db.cursor(row_factory=dict_row).execute(query, (building_id, most)).fetchall()


def set_private(db, building_id, event_id, private):
    """C4: returns False when this is not a tanker of this building."""
    query = "UPDATE events SET private = %s WHERE id = %s AND building_id = %s AND kind = 'arrived'"
    return db.execute(query, (private, event_id, building_id)).rowcount == 1


def set_prices(db, building_id, board_5000, board_10000, private_5000, private_10000):
    db.execute(
        """
        UPDATE buildings SET board_price_5000 = %s, board_price_10000 = %s,
            private_price_5000 = %s, private_price_10000 = %s WHERE id = %s
        """,
        (board_5000, board_10000, private_5000, private_10000, building_id),
    )


# Logins


def set_login(db, building_id, login, password_hash):
    """A new password also ends every old login."""
    db.execute("UPDATE buildings SET login = %s, password_hash = %s WHERE id = %s", (login, password_hash, building_id))
    db.execute("DELETE FROM sessions WHERE building_id = %s", (building_id,))


def find_login(db, login):
    cursor = db.cursor(row_factory=class_row(Building))
    return cursor.execute("SELECT * FROM buildings WHERE login = %s", (login,)).fetchone()


def start_session(db, building_id, token_hash, ends_at):
    db.execute("DELETE FROM sessions WHERE ends_at < now()")
    db.execute("INSERT INTO sessions VALUES (%s, %s, %s)", (token_hash, building_id, ends_at))


def find_session(db, token_hash, now):
    """The ID of the building that is logged in, or None."""
    query = "SELECT building_id FROM sessions WHERE token_hash = %s AND ends_at > %s"
    row = db.execute(query, (token_hash, now)).fetchone()
    return row and row[0]


def end_session(db, token_hash):
    db.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash,))


# People


def add_person(db, building_id, name, role, language, email=None):
    """The person sends the join code once, and is then known by Meta's user ID (W3)."""
    cursor = db.cursor(row_factory=class_row(Person))
    return cursor.execute(
        """
        INSERT INTO people (building_id, name, role, language, email, join_code)
        VALUES (%s, %s, %s, %s, %s, %s) RETURNING *
        """,
        (building_id, name, role, language, email, secrets.token_hex(5)),
    ).fetchone()


def join(db, code, whatsapp_id):
    """Link a WhatsApp user to the person with this code. The code then stops working."""
    cursor = db.cursor(row_factory=class_row(Person))
    query = "UPDATE people SET whatsapp_id = %s, join_code = NULL WHERE join_code = %s RETURNING *"
    return cursor.execute(query, (whatsapp_id, code)).fetchone()


def find_person(db, whatsapp_id):
    """The row stays locked until the end, so two messages at once can't mix."""
    cursor = db.cursor(row_factory=class_row(Person))
    return cursor.execute("SELECT * FROM people WHERE whatsapp_id = %s FOR UPDATE", (whatsapp_id,)).fetchone()


def load_people(db, building_id):
    cursor = db.cursor(row_factory=class_row(Person))
    return cursor.execute("SELECT * FROM people WHERE building_id = %s ORDER BY id", (building_id,)).fetchall()


def update_person(db, person_id, waiting, last_message_at):
    waiting = waiting and Jsonb(asdict(waiting) | {"time": waiting.time.isoformat()})
    query = "UPDATE people SET waiting = %s, last_message_at = %s WHERE id = %s"
    db.execute(query, (waiting, last_message_at, person_id))


def delete_person(db, building_id, person_id):
    db.execute("DELETE FROM people WHERE id = %s AND building_id = %s", (person_id, building_id))


# WhatsApp messages, forecasts, alerts and notices


def is_new_message(db, message_id):
    """W4: True only the first time."""
    id_hash = hashlib.sha256(message_id.encode()).hexdigest()
    query = "INSERT INTO seen_messages (id_hash) VALUES (%s) ON CONFLICT DO NOTHING"
    return db.execute(query, (id_hash,)).rowcount == 1


def forget_old_messages(db):
    """Meta repeats a message for at most 7 days."""
    db.execute("DELETE FROM seen_messages WHERE seen_at < now() - interval '10 days'")


def save_forecast(db, building_id, forecast, replayed=False):
    """A2: a saved forecast is never changed, so a second one for the same moment is dropped."""
    db.execute(
        """
        INSERT INTO forecasts (building_id, time, litres, typical_use, last_day_use, replayed)
        VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING
        """,
        (building_id, forecast.time, forecast.litres, forecast.typical_use, forecast.last_day_use, replayed),
    )


def load_forecasts(db, building_id, replayed=False):
    cursor = db.cursor(row_factory=class_row(SavedForecast))
    query = """
        SELECT time, litres, typical_use, last_day_use FROM forecasts
        WHERE building_id = %s AND replayed = %s ORDER BY time
        """
    return cursor.execute(query, (building_id, replayed)).fetchall()


def save_alert(db, building_id, alert):
    query = "INSERT INTO alerts (building_id, time, litres) VALUES (%s, %s, %s)"
    db.execute(query, (building_id, alert.time, alert.litres))


def settle_alerts(db, building_id):
    db.execute("UPDATE alerts SET settled = true WHERE building_id = %s AND NOT settled", (building_id,))


def last_alert(db, building_id):
    cursor = db.cursor(row_factory=class_row(LastAlert))
    query = "SELECT time, litres, settled FROM alerts WHERE building_id = %s ORDER BY time DESC LIMIT 1"
    return cursor.execute(query, (building_id,)).fetchone()


def was_noticed(db, name):
    """W7: did the owner get this email already?"""
    return db.execute("SELECT 1 FROM notices WHERE name = %s", (name,)).fetchone() is not None


def save_notice(db, name):
    db.execute("INSERT INTO notices VALUES (%s) ON CONFLICT DO NOTHING", (name,))
