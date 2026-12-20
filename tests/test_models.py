"""Testes da tabela users (rodam no banco de testes)."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


async def test_new_user_gets_id_and_dates_from_the_database(db_session: AsyncSession) -> None:
    user = User(google_sub="google-123", email="ana@example.com", name="Ana")
    db_session.add(user)
    await db_session.commit()
    # Lê de volta o que o próprio banco preencheu: o id e as datas.
    await db_session.refresh(user)

    assert user.id is not None
    assert user.created_at.tzinfo is not None  # a data guarda o fuso horário
    assert user.last_login_at is not None


async def test_two_users_cannot_have_the_same_google_sub(db_session: AsyncSession) -> None:
    db_session.add(User(google_sub="google-123", email="ana@example.com"))
    await db_session.commit()

    db_session.add(User(google_sub="google-123", email="outra@example.com"))
    with pytest.raises(IntegrityError):
        await db_session.commit()


async def test_each_test_starts_with_an_empty_table(db_session: AsyncSession) -> None:
    # Os testes acima gravaram usuários, mas tudo foi desfeito no fim de cada um.
    assert (await db_session.scalars(select(User))).all() == []
