"""Conexão com o PostgreSQL usando o SQLAlchemy no modo assíncrono (driver asyncpg)."""

import logging
from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings

logger = logging.getLogger(__name__)

# Criados na primeira vez que forem usados (e não ao importar o módulo),
# para que os testes possam rodar sem banco.
_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Retorna o "engine": o objeto que guarda o pool de conexões com o banco."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database_url,
            # Em desenvolvimento, mostra no log todo SQL executado.
            echo=settings.app_env == "dev",
            # Testa a conexão antes de usá-la (o banco pode ter reiniciado).
            pool_pre_ping=True,
            # Desiste de conectar depois de 5 segundos, em vez do padrão de 60.
            connect_args={"timeout": 5},
        )
    return _engine


async def dispose_engine() -> None:
    """Fecha todas as conexões do pool (chamado quando a API é desligada)."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Retorna a "fábrica" de sessões: cada sessão é uma conversa com o banco."""
    global _session_factory
    if _session_factory is None:
        # expire_on_commit=False: os objetos continuam legíveis depois do commit. No modo
        # assíncrono isso evita que o SQLAlchemy tente reler dados do banco "escondido".
        _session_factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _session_factory


async def get_session() -> AsyncIterator[AsyncSession]:
    """Dependência do FastAPI: abre uma sessão para a requisição e fecha quando ela termina."""
    async with get_session_factory()() as session:
        yield session


async def check_database() -> bool:
    """Retorna True se o banco responde a um SELECT 1, e False se não responde."""
    try:
        async with get_engine().connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception as error:
        # Qualquer falha (banco desligado, senha errada, rede) conta como "fora do ar".
        logger.warning("Banco de dados indisponível: %r", error)
        return False
    return True
