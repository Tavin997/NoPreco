"""Tabelas do banco de dados, descritas como classes Python (modelos do SQLAlchemy).

Ao mudar algo aqui, crie uma migração: uv run alembic revision --autogenerate -m "o que mudou"
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Identity, MetaData, String, func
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


class UserSession(Base):
    """Uma sessão aberta: cada login, em cada navegador ou aparelho, vira uma linha.

    O navegador guarda um código aleatório no cookie nopreco_session. Aqui fica só a
    "impressão digital" (hash) desse código: quem copiar o banco não consegue usar as sessões.
    As regras de uso (prazo, renovação, auto-login) ficam em app/user_sessions.py.
    """

    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    # De quem é a sessão. ondelete="CASCADE": se a conta for apagada, as sessões dela também são.
    # index=True: deixa rápido achar todas as sessões de uma conta (ex.: "sair de todos os
    # aparelhos", ou apagar as vencidas).
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # Impressão digital do código do cookie: SHA-256 em hexadecimal, sempre 64 caracteres.
    # unique=True: cada código aponta para uma sessão só, e a busca por ele é rápida.
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Último uso registrado (gravado no máximo uma vez por dia) e quando a sessão vence.
    last_used_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
