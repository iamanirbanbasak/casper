"""Alembic environment — async, wired to the app's settings and metadata.

Uses SQLAlchemy's async engine (per the Alembic asyncio cookbook). `render_as_batch=True` keeps
SQLite ALTERs working for future migrations. The DB URL comes from app settings so migrations always
target the same database as the app, on either dialect.
"""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context

from app.config import get_settings
from app.db.base import Base, make_engine
import app.db.models  # noqa: F401  # populate Base.metadata

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Inject the real DB URL from app settings.
config.set_main_option("sqlalchemy.url", get_settings().database_url)

target_metadata = Base.metadata


def _render_item(type_, obj, autogen_context):
    """Render the custom EncryptedString as its DB impl so migrations don't import app types."""
    from app.db.types import EncryptedString

    if type_ == "type" and isinstance(obj, EncryptedString):
        return "sa.Text()"
    return False


def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,
        compare_type=True,
        render_item=_render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    # Use the app's engine factory so libpq->asyncpg URL normalization + SSL connect_args apply.
    connectable = make_engine()
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_async_migrations())
