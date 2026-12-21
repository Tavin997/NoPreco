"""Testes das tabelas users e user_sessions (rodam no banco de testes)."""

from datetime import timedelta

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, UserSession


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


async def add_session(db_session: AsyncSession, user: User, token_hash: str) -> None:
    db_session.add(
        UserSession(
            user_id=user.id, token_hash=token_hash, expires_at=func.now() + timedelta(days=30)
        )
    )
    await db_session.commit()


async def test_deleting_an_account_deletes_its_sessions(db_session: AsyncSession) -> None:
    user = User(google_sub="google-123", email="ana@example.com")
    db_session.add(user)
    await db_session.flush()
    await add_session(db_session, user, "a" * 64)
    await add_session(db_session, user, "b" * 64)

    await db_session.execute(delete(User).where(User.id == user.id))
    await db_session.commit()

    # ON DELETE CASCADE: o próprio banco apagou as sessões da conta.
    assert await db_session.scalar(select(func.count()).select_from(UserSession)) == 0


async def test_two_sessions_cannot_have_the_same_code(db_session: AsyncSession) -> None:
    user = User(google_sub="google-123", email="ana@example.com")
    db_session.add(user)
    await db_session.flush()
    await add_session(db_session, user, "a" * 64)

    with pytest.raises(IntegrityError):
        await add_session(db_session, user, "a" * 64)
