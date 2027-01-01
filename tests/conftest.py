import pytest

from app import database
from tests.database_help import URL


@pytest.fixture
def db():
    """An empty database. Everything in it is deleted first, so its name must end with "test"."""
    with database.connect(URL) as connection:
        assert connection.info.dbname.endswith("test"), "This is not a test database"
        connection.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
        database.create_tables(connection)
        yield connection
