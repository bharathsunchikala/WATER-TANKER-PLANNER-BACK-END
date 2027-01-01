"""Copies the messages of a building to a file, or loads them from one (SPEC.md, H6 and A8).

    python -m app.readings save CODE > readings.csv
    python -m app.readings load CODE < paper.csv

The file has the columns time, kind, feet, litres and private. A time without a zone is India time.
"""

import argparse
import csv
import io
import os
import sys
from datetime import datetime, timezone

from app import database
from app.accuracy import replay
from app.forecast import INDIA, Event, to_reading
from app.messages import BIGGEST_TANKER, SMALLEST_TANKER, is_tanker_size

COLUMNS = ["time", "kind", "feet", "litres", "private"]
KINDS = ("level", "finished", "booked", "arrived", "tap")
YES_OR_NO = {"yes": True, "private": True, "true": True, "1": True, "no": False, "false": False, "0": False, "": False}


def export_text(db, building):
    """H6: everything that is needed to build the history again."""
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(COLUMNS)
    for event in database.load_events(db, building.id):
        numbers = ["" if number is None else number for number in (event.feet, event.litres)]
        writer.writerow([event.time.astimezone(INDIA).isoformat(), event.kind, *numbers, "yes" if event.private else ""])
    return text.getvalue()


def load_text(db, building, text, now):
    """A8: add the messages from a file, and replay the forecasts that its readings would have made."""
    known = database.load_events(db, building.id)
    events = []
    for number, row in enumerate(csv.DictReader(text.splitlines()), start=2):
        try:
            events.append(read_row(row, building.sump, now))
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            sys.exit(f"Nothing was loaded. Please check line {number}: {error}")
    known_already = {what_happened(event) for event in known}
    new = [event for event in events if what_happened(event) not in known_already]
    database.save_events(db, building.id, new)
    from_paper = {event.time for event in new if to_reading(event, building.sump)}
    for forecast in replay([*known, *new], building.sump) if from_paper else []:
        if forecast.time in from_paper:
            database.save_forecast(db, building.id, forecast, replayed=True)
    return len(new)


def what_happened(event):
    """Two rows with the same of this are the same message. The committee may have changed "private" since."""
    return event.kind, event.time, event.feet, event.litres


def read_row(row, sump, now):
    if None in row:  # this is where Python puts values without a column
        raise ValueError("there are more values than columns")
    kind = row["kind"].strip()
    if kind not in KINDS:
        raise ValueError(f"the kind must be one of {', '.join(KINDS)}")
    feet = float(row["feet"]) if kind == "level" else None
    litres = float(row["litres"]) if kind == "arrived" else None
    if feet is not None and not 0 <= feet <= sump.full_depth_ft:
        raise ValueError(f"the level must be between 0 and {sump.full_depth_ft} feet")
    if litres is not None and not is_tanker_size(litres):
        raise ValueError(f"a tanker has between {SMALLEST_TANKER} and {BIGGEST_TANKER} litres")
    private = (row.get("private") or "").strip().lower()
    if private not in YES_OR_NO:
        raise ValueError("private must be yes or no")
    return Event(kind, read_time(row["time"].strip(), now), feet, litres, private=kind == "arrived" and YES_OR_NO[private])


def read_time(text, now):
    if ":" not in text:
        raise ValueError("the time of day is missing")
    time = datetime.fromisoformat(text)
    if time.tzinfo is None:
        time = time.replace(tzinfo=INDIA)
    if time.year < 2020 or time > now:
        raise ValueError("the time must be between 2020 and now")
    return time


def decode(data):
    """Windows PowerShell writes files in UTF-16, and most other programs in UTF-8."""
    return data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")


def main():
    parser = argparse.ArgumentParser(description="Save the messages of a building to a file, or load them from one.")
    parser.add_argument("action", choices=["save", "load"])
    parser.add_argument("code", help="the last part of the residents' private link")
    given = parser.parse_args()
    with database.connect(os.environ["DATABASE_URL"]) as db:
        building = database.find_building(db, given.code) or parser.error("there is no building with this code")
        if given.action == "save":
            print(export_text(db, building), end="")
        else:
            text = decode(sys.stdin.buffer.read())
            print(f"{load_text(db, building, text, datetime.now(timezone.utc))} new messages loaded")


if __name__ == "__main__":
    main()
