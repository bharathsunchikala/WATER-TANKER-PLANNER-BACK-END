from alembic import context
from sqlalchemy import create_engine

from app.core.config import Settings
from app.ml.paths import DATA
from app.models.tables import Base


def migrate(connection):
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


provided = context.config.attributes.get("connection")
if provided is not None:
    migrate(provided)
else:
    DATA.mkdir(exist_ok=True)
    with create_engine(Settings().url).begin() as connection:
        migrate(connection)
