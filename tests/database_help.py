"""Help for the tests that need a real PostgreSQL database."""

import os

import pytest

from app import database

URL = os.environ.get("TEST_DATABASE_URL")
needs_database = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")


def add_building(db, **changes):
    values = {"name": "Test house", "label": "real building", "full_litres": 10_000, "full_depth_ft": 6, "flats": 10}
    return database.add_building(db, **(values | changes))
