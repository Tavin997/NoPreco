"""Sessões de quem está logado, guardadas no banco (tabela user_sessions).

Como funciona:
1. No login, a API sorteia um código aleatório e o manda ao navegador no cookie
   nopreco_session. No banco fica só a "impressão digital" do código (hash SHA-256): quem
   copiar o banco não consegue usar as sessões.
2. A cada requisição, o navegador devolve o cookie sozinho, e a API procura a impressão
   digital na tabela. Achou uma sessão que não venceu? A pessoa entra direto, sem passar pelo
   Google. É o auto-login: o front chama GET /api/auth/me assim que a página abre.
3. A sessão vence depois de 30 dias sem uso. Cada visita renova o prazo, mas a renovação é
   gravada no máximo uma vez por dia, para não escrever no banco a cada requisição.
4. No "Sair", a sessão é apagada do banco: qualquer cópia do cookie para de funcionar na hora.

Cada login, em cada navegador ou aparelho, tem a própria sessão: várias pessoas (e a mesma
pessoa em vários aparelhos) ficam logadas ao mesmo tempo.

As datas são calculadas pelo próprio PostgreSQL (now()), e não pelo Python: assim, todas vêm
do mesmo relógio.
"""

import hashlib
import secrets
from datetime import timedelta
from typing import Any

from fastapi import Response
from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.models import User, UserSession

# Nome do cookie que leva o código da sessão.
SESSION_COOKIE = "nopreco_session"
# A sessão vence depois deste tempo sem uso...
IDLE_TIMEOUT = timedelta(days=30)
# ...e o uso é gravado (renovando o prazo) no máximo uma vez a cada este intervalo.
RENEW_INTERVAL = timedelta(days=1)


def fingerprint(token: str) -> str:
    """A "impressão digital" do código do cookie (SHA-256, em hexadecimal): é o que fica no banco.

    O código tem 256 bits aleatórios, então não dá para descobri-lo a partir da impressão
    digital, nem adivinhá-lo. (Senhas, que as pessoas escolhem, precisam de um cálculo lento,
    como o Argon2; um código sorteado assim, não.)
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def create_session(db: AsyncSession, user_id: int) -> str:
    """Abre uma sessão para a conta e devolve o código que vai no cookie.

    Não faz o commit: quem chama decide quando gravar, junto com o resto do login.
    """
    # Aproveita para apagar as sessões vencidas desta conta: a tabela não cresce sem fim.
    await db.execute(
        delete(UserSession).where(
            UserSession.user_id == user_id, UserSession.expires_at <= func.now()
        )
    )
    token = secrets.token_urlsafe(32)  # 32 bytes = 256 bits sorteados
    await db.execute(
        insert(UserSession).values(
            user_id=user_id,
            token_hash=fingerprint(token),
            expires_at=func.now() + IDLE_TIMEOUT,
        )
    )
    return token


async def find_user(db: AsyncSession, token: str) -> tuple[User, bool] | None:
    """Procura a sessão do código e devolve a conta dona dela, ou None se não houver.

    Só valem sessões que ainda não venceram. O segundo valor diz se o prazo foi renovado
    agora: nesse caso, quem chama faz o commit e manda o cookie de novo, com a validade
    renovada.
    """
    token_hash = fingerprint(token)
    row = (
        await db.execute(
            select(User, (UserSession.last_used_at < func.now() - RENEW_INTERVAL).label("stale"))
            .join(UserSession, UserSession.user_id == User.id)
            .where(UserSession.token_hash == token_hash, UserSession.expires_at > func.now())
        )
    ).one_or_none()
    if row is None:
        return None

    user, renew = row
    if renew:
        await db.execute(
            update(UserSession)
            .where(UserSession.token_hash == token_hash)
            .values(last_used_at=func.now(), expires_at=func.now() + IDLE_TIMEOUT)
        )
    return user, renew


async def delete_session(db: AsyncSession, token: str) -> None:
    """Apaga a sessão do código, se ela existir. Não faz o commit."""
    await db.execute(delete(UserSession).where(UserSession.token_hash == fingerprint(token)))


def _cookie_options(settings: Settings) -> dict[str, Any]:
    return {
        "path": "/",
        # O JavaScript da página não consegue ler o cookie.
        "httponly": True,
        # O navegador não manda o cookie em formulários e chamadas que partam de outros sites.
        "samesite": "lax",
        # Cookie só trafega por HTTPS quando o site estiver em HTTPS, como em produção.
        "secure": settings.public_url.startswith("https://"),
    }


def set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    """Manda o navegador guardar o código da sessão (ou renovar a validade do cookie)."""
    max_age = int(IDLE_TIMEOUT.total_seconds())
    response.set_cookie(SESSION_COOKIE, token, max_age=max_age, **_cookie_options(settings))


def clear_session_cookie(response: Response, settings: Settings) -> None:
    """Manda o navegador apagar o cookie da sessão."""
    response.delete_cookie(SESSION_COOKIE, **_cookie_options(settings))
