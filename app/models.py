"""Tabelas do banco de dados, descritas como classes Python (modelos do SQLAlchemy).

Ao mudar algo aqui, crie uma migração: uv run alembic revision --autogenerate -m "o que mudou"
"""

from datetime import datetime

from sqlalchemy import DateTime, Identity, MetaData, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Padrão de nomes para chaves e índices (ex.: "uq_users_google_sub"). Sem isso, o PostgreSQL
# inventa os nomes, e o Alembic não consegue apagar ou alterar essas regras em migrações futuras.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base de todos os modelos. Guarda a descrição de todas as tabelas (o "metadata")."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class User(Base):
    """Uma pessoa com conta no NoPreco. A conta é criada no primeiro login com o Google."""

    __tablename__ = "users"

    # Número gerado pelo próprio banco (1, 2, 3...). IDENTITY é a forma recomendada pelo
    # PostgreSQL para tabelas novas; a antiga, SERIAL, complica permissões e cópias de tabela.
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    # Identificador fixo da conta Google (o "sub" do OpenID Connect). A pessoa pode trocar
    # o e-mail da conta, mas o sub nunca muda: é por ele que reconhecemos quem está entrando.
    google_sub: Mapped[str] = mapped_column(String(255), unique=True)
    # Para onde vão os avisos de preço. Atualizado a cada login (o tamanho máximo de um e-mail é 320).
    email: Mapped[str] = mapped_column(String(320))
    name: Mapped[str | None] = mapped_column(String(255))
    # "timezone=True" guarda o fuso junto (TIMESTAMPTZ). "server_default" deixa o próprio
    # banco preencher a data e hora atuais ao criar a linha.
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_login_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
