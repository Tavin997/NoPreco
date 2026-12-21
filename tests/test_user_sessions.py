"""Testes das sessões guardadas no banco: o auto-login, o prazo, a renovação e o "Sair".

As sessões são abertas direto pela função que o login usa (create_session), sem passar pelo
Google: o caminho do login em si é testado em test_auth.py. As requisições mandam o cookie
no cabeçalho Cookie, exatamente como o navegador faz.

Sobre as datas: dentro de uma transação, o now() do PostgreSQL devolve sempre o mesmo
instante (o do começo da transação). Cada teste roda numa transação só, desfeita no fim, então
"o relógio não anda" durante o teste. Para simular uma sessão antiga ou vencida, os testes
mudam as datas dela no banco, contando a partir desse now().
"""

from datetime import timedelta

import httpx
import respx
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, UserSession
from app.user_sessions import IDLE_TIMEOUT, SESSION_COOKIE, create_session, fingerprint


async def new_user(
    db_session: AsyncSession, google_sub: str = "google-123", name: str = "Ana"
) -> User:
    user = User(google_sub=google_sub, email=f"{name.lower()}@example.com", name=name)
    db_session.add(user)
    await db_session.flush()  # grava agora, para o banco preencher o id
    return user


async def open_session(db_session: AsyncSession, user: User) -> str:
    """Abre uma sessão para a conta, como o login faz, e devolve o código que iria no cookie."""
    token = await create_session(db_session, user.id)
    await db_session.commit()
    return token


def browser_with(token: str) -> dict[str, str]:
    """O cabeçalho que um navegador com o cookie da sessão manda em cada requisição."""
    return {"cookie": f"{SESSION_COOKIE}={token}"}


async def me(client: httpx.AsyncClient, token: str) -> httpx.Response:
    """Chama a rota do auto-login (GET /api/auth/me) com o cookie da sessão."""
    return await client.get("/api/auth/me", headers=browser_with(token))


def session_cookie_sent(response: httpx.Response) -> str | None:
    """O Set-Cookie do cookie da sessão, se a resposta trouxer um (em minúsculas)."""
    for header in response.headers.get_list("set-cookie"):
        if header.startswith(f"{SESSION_COOKIE}="):
            return header.lower()
    return None


async def set_session_dates(
    db_session: AsyncSession, token: str, *, last_used: timedelta, expires: timedelta
) -> None:
    """Muda as datas da sessão: `last_used` é há quanto tempo ela foi usada; `expires`, quanto
    falta para ela vencer (negativo: já venceu)."""
    await db_session.execute(
        update(UserSession)
        .where(UserSession.token_hash == fingerprint(token))
        .values(last_used_at=func.now() - last_used, expires_at=func.now() + expires)
    )
    await db_session.commit()


async def session_dates(db_session: AsyncSession, token: str) -> tuple[timedelta, timedelta]:
    """Há quanto tempo a sessão foi usada e quanto falta para ela vencer, pelo relógio do banco."""
    used_ago, expires_in = (
        await db_session.execute(
            select(func.now() - UserSession.last_used_at, UserSession.expires_at - func.now())
            .where(UserSession.token_hash == fingerprint(token))
            .execution_options(populate_existing=True)
        )
    ).one()
    return used_ago, expires_in


async def test_open_session_logs_in_without_going_to_google(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    user = await new_user(db_session)
    token = await open_session(db_session, user)

    # respx sem nenhum endereço simulado: se a API tentasse falar com o Google (ou com qualquer
    # outro site), o teste falharia. O auto-login só consulta o banco.
    with respx.mock():
        response = await me(client, token)

    assert response.status_code == 200
    assert response.json() == {"id": user.id, "email": "ana@example.com", "name": "Ana"}


async def test_unknown_code_is_refused_and_the_browser_is_told_to_forget_it(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    user = await new_user(db_session)
    token = await open_session(db_session, user)

    # Um código inventado, e um quase igual ao verdadeiro: nenhum dos dois abre a sessão.
    for guess in ("codigo-inventado", token[:-1] + ("A" if token[-1] != "A" else "B")):
        response = await me(client, guess)

        assert response.status_code == 401
        assert "max-age=0" in session_cookie_sent(response)


async def test_expired_session_is_refused_and_the_browser_is_told_to_forget_it(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    user = await new_user(db_session)
    token = await open_session(db_session, user)
    # 30 dias sem uso: venceu há um segundo.
    await set_session_dates(
        db_session,
        token,
        last_used=IDLE_TIMEOUT + timedelta(seconds=1),
        expires=-timedelta(seconds=1),
    )

    response = await me(client, token)

    assert response.status_code == 401
    assert "max-age=0" in session_cookie_sent(response)


async def test_session_used_more_than_a_day_ago_gets_30_more_days(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    user = await new_user(db_session)
    token = await open_session(db_session, user)
    # Última visita há 2 dias: faltavam 28 dias para vencer.
    await set_session_dates(
        db_session, token, last_used=timedelta(days=2), expires=IDLE_TIMEOUT - timedelta(days=2)
    )

    response = await me(client, token)

    assert response.status_code == 200
    # O prazo voltou a ser de 30 dias, contados de agora...
    assert await session_dates(db_session, token) == (timedelta(0), IDLE_TIMEOUT)
    # ...e o navegador recebeu o mesmo cookie de novo, com a validade renovada.
    assert response.cookies[SESSION_COOKIE] == token
    assert f"max-age={int(IDLE_TIMEOUT.total_seconds())}" in session_cookie_sent(response)


async def test_session_used_less_than_a_day_ago_is_not_written_again(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    user = await new_user(db_session)
    token = await open_session(db_session, user)
    dates = (timedelta(hours=23), IDLE_TIMEOUT - timedelta(hours=23))
    await set_session_dates(db_session, token, last_used=dates[0], expires=dates[1])

    response = await me(client, token)

    # Entrou, mas sem nenhuma gravação no banco e sem mandar o cookie de novo: a renovação
    # fica para a primeira visita depois de completar um dia.
    assert response.status_code == 200
    assert await session_dates(db_session, token) == dates
    assert session_cookie_sent(response) is None


async def test_logout_also_stops_every_copy_of_the_cookie(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    user = await new_user(db_session)
    token = await open_session(db_session, user)
    # Ex.: alguém copiou o cookie de um computador emprestado antes de a pessoa sair.
    copy = token

    response = await client.post("/api/auth/logout", headers=browser_with(token))

    assert response.status_code == 204
    assert "max-age=0" in session_cookie_sent(response)
    # A sessão não existe mais no banco, então a cópia também não serve para nada.
    assert (await me(client, copy)).status_code == 401


async def test_logout_without_a_session_does_not_fail(client: httpx.AsyncClient) -> None:
    # Ex.: dois cliques seguidos em "Sair".
    response = await client.post("/api/auth/logout")

    assert response.status_code == 204


async def test_several_people_and_devices_stay_logged_in_at_the_same_time(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    ana = await new_user(db_session)
    bruno = await new_user(db_session, google_sub="google-456", name="Bruno")
    ana_computer = await open_session(db_session, ana)
    ana_phone = await open_session(db_session, ana)
    bruno_computer = await open_session(db_session, bruno)

    for token, owner in [(ana_computer, ana), (ana_phone, ana), (bruno_computer, bruno)]:
        response = await me(client, token)
        assert response.status_code == 200
        assert response.json()["id"] == owner.id

    # Ana sai no celular: só aquela sessão acaba.
    await client.post("/api/auth/logout", headers=browser_with(ana_phone))

    assert (await me(client, ana_phone)).status_code == 401
    assert (await me(client, ana_computer)).status_code == 200
    assert (await me(client, bruno_computer)).status_code == 200
