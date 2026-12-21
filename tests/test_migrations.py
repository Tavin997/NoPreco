"""Testes das migrações do Alembic (rodam no banco de testes)."""

import asyncio

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool


async def table_names(database_url: URL) -> list[str]:
    """Lista as tabelas que existem no banco."""
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            return await connection.run_sync(lambda conn: inspect(conn).get_table_names())
    finally:
        await engine.dispose()


async def test_migrations_can_be_undone_and_applied_again(
    test_database_url: URL, alembic_test_config: Config
) -> None:
    # O Alembic usa asyncio.run() por dentro; asyncio.to_thread o roda numa thread à parte.
    tables = {"users", "user_sessions"}
    await asyncio.to_thread(command.downgrade, alembic_test_config, "base")
    assert tables.isdisjoint(await table_names(test_database_url))

    await asyncio.to_thread(command.upgrade, alembic_test_config, "head")
    assert tables <= set(await table_names(test_database_url))


async def test_models_match_migrations(alembic_test_config: Config) -> None:
    # Falha se alguém mudar app/models.py e esquecer de criar a migração correspondente.
    await asyncio.to_thread(command.check, alembic_test_config)
