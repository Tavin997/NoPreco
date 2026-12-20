"""Ambiente do Alembic: diz onde está o banco e quais são as tabelas do projeto.

O Alembic executa este arquivo a cada comando (upgrade, downgrade, revision --autogenerate...).
"""

import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import URL, Connection
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context
from app.config import get_settings
from app.models import Base

# Configurações do alembic.ini.
config = context.config

# Os testes chamam o Alembic de dentro do pytest e passam o endereço do banco de testes
# em config.attributes["database_url"]. Nesse caso, a configuração de logs do alembic.ini
# não é aplicada, para não bagunçar os logs do pytest.
if config.config_file_name is not None and "database_url" not in config.attributes:
    fileConfig(config.config_file_name)

# A descrição das tabelas (os modelos de app/models.py). O "--autogenerate" compara
# isto com o banco de verdade para escrever as migrações.
target_metadata = Base.metadata


def get_url() -> URL:
    """Endereço do banco: o de testes, se foi passado, ou o das configurações (.env.db.local)."""
    return config.attributes.get("database_url") or get_settings().database_url


def run_migrations_offline() -> None:
    """Modo "offline" (comandos com --sql): gera o SQL das migrações sem conectar ao banco."""
    context.configure(
        url=get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Abre uma conexão com o banco (sem pool: é uma conexão só) e roda as migrações."""
    connectable = create_async_engine(get_url(), poolclass=pool.NullPool)

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Modo normal: conecta ao banco e aplica as migrações."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
