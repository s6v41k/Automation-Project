from alembic import context

from app import models  # noqa: F401  (registers every table on Base.metadata)
from app.config import DATABASE_URL
from app.database import Base, engine

target_metadata = Base.metadata


def run_migrations_online() -> None:
    # Reuse the app's engine (same URL, same driver) unless a caller handed us a connection,
    # which is how app.migrate runs this inside its own transaction.
    connection = context.config.attributes.get("connection")
    if connection is not None:
        _run(connection)
        return
    with engine.connect() as connection:
        _run(connection)


def _run(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        render_as_batch=connection.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(url=DATABASE_URL, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    run_migrations_online()
