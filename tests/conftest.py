"""Preparação compartilhada pelos testes (o pytest carrega este arquivo sozinho).

Os testes que usam banco rodam num banco SEPARADO, o "nopreco_test", no mesmo container do
PostgreSQL. Ele é apagado e recriado a cada execução do pytest, com as migrações do Alembic.
O banco de desenvolvimento ("nopreco") nunca é tocado.

Para esses testes, o container do banco precisa estar no ar: docker compose up -d db
"""

import asyncio
import os
from collections.abc import AsyncIterator, Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import BASE_DIR, get_settings
from app.db import get_session

TEST_DATABASE = "nopreco_test"

# Configurações do login nos testes: valores falsos e fixos. Os testes nunca usam as
# credenciais reais do Google nem a chave de sessão de verdade. Variáveis de ambiente têm
# prioridade sobre os arquivos .env, e este arquivo roda antes de os testes importarem a API.
os.environ.update(
    {
        "GOOGLE_CLIENT_ID": "test-client-id.apps.googleusercontent.com",
        "GOOGLE_CLIENT_SECRET": "test-client-secret",
        "SESSION_SECRET_KEY": "test-session-secret-key-only-for-the-tests",
        "PUBLIC_URL": "http://localhost:5173",
    }
)


def _run_in_thread[T](func: Callable[..., T], *args: Any) -> T:
    """Roda func numa thread separada e devolve o resultado.

    A preparação do banco e o Alembic usam asyncio.run(), que cria e fecha o próprio
    "event loop". Numa thread à parte, isso não interfere no loop do pytest-asyncio.
    """
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(func, *args).result()


def _alembic_config(database_url: URL) -> Config:
    """Configuração do Alembic apontando para o banco indicado (lida pelo migrations/env.py)."""
    config = Config(str(BASE_DIR / "alembic.ini"))
    config.attributes["database_url"] = database_url
    return config


async def _recreate_test_database(admin_url: URL) -> None:
    """Apaga e cria de novo o banco de testes.

    A conexão é feita no banco principal só para isso, porque um banco não pode apagar a si mesmo.
    AUTOCOMMIT porque o PostgreSQL não cria nem apaga bancos dentro de uma transação.
    """
    engine = create_async_engine(admin_url, poolclass=NullPool, isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as connection:
            # WITH (FORCE) derruba conexões que tenham sobrado de uma execução anterior.
            await connection.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DATABASE}" WITH (FORCE)'))
            await connection.execute(text(f'CREATE DATABASE "{TEST_DATABASE}"'))
    finally:
        await engine.dispose()


@pytest.fixture(scope="session")
def test_database_url() -> URL:
    """Recria o banco de testes e aplica as migrações. Roda uma vez por execução do pytest."""
    settings = get_settings()
    # Trava de segurança: o banco apagado aqui nunca pode ser o de desenvolvimento.
    assert settings.postgres_db != TEST_DATABASE

    try:
        _run_in_thread(asyncio.run, _recreate_test_database(settings.database_url))
    except Exception as error:
        # pytrace=False: mostra só a mensagem, sem o rastreamento (traceback) do Python.
        pytest.fail(
            f"Não consegui preparar o banco de testes ({error!r}). "
            "O container do banco está no ar? Rode: docker compose up -d db",
            pytrace=False,
        )

    url = settings.database_url.set(database=TEST_DATABASE)
    _run_in_thread(command.upgrade, _alembic_config(url), "head")
    return url


@pytest.fixture
def alembic_test_config(test_database_url: URL) -> Config:
    """Configuração do Alembic apontando para o banco de testes."""
    return _alembic_config(test_database_url)


@pytest.fixture
async def db_connection(test_database_url: URL) -> AsyncIterator[AsyncConnection]:
    """Conexão com o banco de testes, dentro de uma transação desfeita no fim do teste.

    Nada do que o teste gravar fica no banco: no fim, um rollback desfaz tudo. Assim cada
    teste começa com as tabelas vazias.
    """
    engine = create_async_engine(test_database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            try:
                yield connection
            finally:
                await transaction.rollback()
    finally:
        await engine.dispose()


def _session_on(connection: AsyncConnection) -> AsyncSession:
    """Sessão que trabalha dentro da transação do teste.

    Os "commits" do código viram SAVEPOINTs (pontos de salvamento) dentro dela: funcionam
    normalmente durante o teste, mas o rollback do fim desfaz tudo.
    """
    return AsyncSession(
        bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
    )


@pytest.fixture
async def db_session(db_connection: AsyncConnection) -> AsyncIterator[AsyncSession]:
    """Sessão no banco de testes, para o próprio teste preparar e conferir os dados."""
    async with _session_on(db_connection) as session:
        yield session


@pytest.fixture
async def client(db_connection: AsyncConnection) -> AsyncIterator[AsyncClient]:
    """Cliente HTTP que conversa direto com a API (sem rede), usando o banco de testes.

    Como na API de verdade, cada requisição ganha a própria sessão do banco. Todas trabalham
    dentro da transação do teste, desfeita no fim.
    """
    # Importado aqui, e não no topo, para a API carregar já com as configurações de teste.
    from app.main import app

    async def session_per_request() -> AsyncIterator[AsyncSession]:
        async with _session_on(db_connection) as session:
            yield session

    app.dependency_overrides[get_session] = session_per_request
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.clear()
