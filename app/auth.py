"""Login com o Google (OAuth 2.0 + OpenID Connect), feito pela própria API com a Authlib.

O caminho de um login:
1. GET /api/auth/login manda o navegador para a página de login do Google.
2. O Google devolve o navegador para GET /api/auth/callback, com um código de uso único.
3. A API troca esse código pelos tokens, numa conversa direta com o Google (servidor a
   servidor), e confere o ID token: assinatura, emissor, destinatário, validade e nonce.
4. A conta é criada (primeiro login) ou atualizada na tabela users, e uma sessão é aberta no
   banco (tabela user_sessions). O navegador recebe o código dela no cookie nopreco_session.

Depois disso, GET /api/auth/me diz quem está logado: é o auto-login, que o front chama assim
que a página abre. POST /api/auth/logout encerra a sessão. As regras das sessões (prazo,
renovação, impressão digital do código) ficam em app/user_sessions.py.
"""

import logging
from functools import lru_cache
from typing import Annotated

import httpx
from authlib.common.errors import AuthlibBaseError
from authlib.integrations.starlette_client import OAuth, OAuthError, StarletteOAuth2App
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from joserfc.errors import JoseError
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app import user_sessions
from app.config import Settings, get_settings
from app.db import get_session
from app.models import User
from app.user_sessions import SESSION_COOKIE

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["autenticação"])

# Onde o Google publica a própria configuração de OpenID Connect: os endereços de login e de
# troca do código, as chaves públicas que assinam os tokens etc. A Authlib lê isso no primeiro
# login e guarda na memória.
GOOGLE_DISCOVERY_URL = "https://accounts.google.com/.well-known/openid-configuration"

# Cookie assinado que existe só durante o login com o Google: guarda o state, o nonce e o
# código do PKCE entre a ida ao Google e a volta. Vale por 10 minutos, tempo de sobra para
# entrar. A sessão de quem já entrou é outra coisa: fica no banco (app/user_sessions.py).
LOGIN_COOKIE = "nopreco_login"
LOGIN_COOKIE_MAX_AGE_SECONDS = 10 * 60


@lru_cache
def _google_client(client_id: str, client_secret: str) -> StarletteOAuth2App:
    """Cria o cliente OAuth do Google uma vez só (ele guarda a configuração do Google na memória)."""
    return OAuth().register(
        name="google",
        client_id=client_id,
        client_secret=client_secret,
        server_metadata_url=GOOGLE_DISCOVERY_URL,
        client_kwargs={
            # openid: o login em si (OpenID Connect); email e profile: o e-mail e o nome.
            "scope": "openid email profile",
            # PKCE: protege o código de uso único, caso alguém o intercepte no caminho.
            "code_challenge_method": "S256",
        },
    )


def get_google(
    settings: Annotated[Settings, Depends(get_settings)],
) -> StarletteOAuth2App | None:
    """Dependência: o cliente do Google, ou None se as credenciais não foram configuradas."""
    if not settings.google_login_enabled:
        logger.warning(
            "Login com o Google não configurado: preencha GOOGLE_CLIENT_ID e GOOGLE_CLIENT_SECRET"
        )
        return None
    return _google_client(
        settings.google_client_id, settings.google_client_secret.get_secret_value()
    )


def _back_to_site(settings: Settings, login_error: str | None = None) -> RedirectResponse:
    """Leva o navegador de volta à página inicial do site, com o motivo do erro, se houver."""
    url = f"{settings.public_url}/"
    if login_error:
        url += f"?login_error={login_error}"
    return RedirectResponse(url, status_code=status.HTTP_302_FOUND)


@router.get("/login", status_code=status.HTTP_302_FOUND)
async def login(
    request: Request,
    google: Annotated[StarletteOAuth2App | None, Depends(get_google)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> RedirectResponse:
    """Manda o navegador para a página de login do Google.

    A Authlib sorteia o state, o nonce e o código do PKCE, guarda os três no cookie do login
    (assinado) e monta o endereço do Google com eles.
    """
    if google is None:
        return _back_to_site(settings, "not_configured")
    redirect_uri = f"{settings.public_url}/api/auth/callback"
    try:
        return await google.authorize_redirect(request, redirect_uri)
    except httpx.HTTPError as error:
        # Na primeira vez, a Authlib busca a configuração do Google; sem internet, falha aqui.
        logger.warning("Não consegui falar com o Google para iniciar o login: %r", error)
        return _back_to_site(settings, "failed")


@router.get("/callback", status_code=status.HTTP_302_FOUND)
async def callback(
    request: Request,
    google: Annotated[StarletteOAuth2App | None, Depends(get_google)],
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[AsyncSession, Depends(get_session)],
) -> RedirectResponse:
    """Volta do Google: confere tudo, cria ou atualiza a conta e abre a sessão."""
    if google is None:
        return _back_to_site(settings, "not_configured")
    try:
        # Confere o state, troca o código pelos tokens (enviando o código do PKCE) e valida
        # o ID token. Qualquer coisa fora do lugar vira uma exceção.
        token = await google.authorize_access_token(request)
    except OAuthError as error:
        # Ex.: a pessoa clicou em "Cancelar" no Google (access_denied) ou o state não confere.
        logger.warning("Login com o Google recusado: %s (%s)", error.error, error.description)
        return _back_to_site(settings, "cancelled" if error.error == "access_denied" else "failed")
    except (AuthlibBaseError, JoseError, httpx.HTTPError) as error:
        # Ex.: ID token com assinatura, destinatário ou nonce inválidos, ou o Google fora do ar.
        logger.warning("Login com o Google falhou: %r", error)
        return _back_to_site(settings, "failed")

    # As informações da pessoa, tiradas do ID token já validado.
    claims = token.get("userinfo")
    if not claims or not claims.get("email"):
        logger.warning("Login com o Google falhou: a resposta não trouxe o ID token com o e-mail")
        return _back_to_site(settings, "failed")
    if claims.get("email_verified") is not True:
        # Os avisos de preço vão para esse e-mail: só aceitamos e-mails confirmados pelo Google.
        logger.warning("Login recusado: o Google não confirmou o e-mail da conta")
        return _back_to_site(settings, "unverified_email")

    user_id = await _save_user(
        db, google_sub=claims["sub"], email=claims["email"], name=claims.get("name")
    )
    # Se este navegador já tinha uma sessão (ex.: entrou de novo sem sair), ela é trocada pela
    # nova, para não sobrar no banco uma sessão que ninguém mais usa.
    previous_token = request.cookies.get(SESSION_COOKIE)
    if previous_token:
        await user_sessions.delete_session(db, previous_token)
    session_token = await user_sessions.create_session(db, user_id)
    await db.commit()  # a conta e a sessão são gravadas juntas

    # O cookie do login (state, nonce, PKCE) já cumpriu o papel: esvaziá-lo faz o navegador
    # apagá-lo. O navegador recebe, no lugar, o cookie com o código da sessão.
    request.session.clear()
    response = _back_to_site(settings)
    user_sessions.set_session_cookie(response, session_token, settings)
    return response


async def _save_user(db: AsyncSession, *, google_sub: str, email: str, name: str | None) -> int:
    """Cria a conta no primeiro login; nos seguintes, atualiza e-mail, nome e data do login.

    "INSERT ... ON CONFLICT DO UPDATE" (um "upsert") faz as duas coisas numa operação só do
    PostgreSQL, sem risco de dois logins ao mesmo tempo criarem a mesma conta duas vezes.
    Não faz o commit: o callback grava a conta e a sessão juntas.
    """
    statement = (
        insert(User)
        .values(google_sub=google_sub, email=email, name=name)
        .on_conflict_do_update(
            index_elements=[User.google_sub],
            set_={"email": email, "name": name, "last_login_at": func.now()},
        )
        .returning(User.id)
    )
    return (await db.execute(statement)).scalar_one()


async def get_current_user(
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    """Dependência: a conta logada, ou erro 401 se ninguém estiver logado.

    Confere no banco o código que veio no cookie: é o auto-login. Qualquer rota que precise
    saber quem está usando o sistema (como as de produtos) usa isto.
    """
    token = request.cookies.get(SESSION_COOKIE)
    found = await user_sessions.find_user(db, token) if token else None
    if found is None:
        headers = None
        if token:
            # Cookie de uma sessão que não existe mais (venceu, foi encerrada ou é falso):
            # a resposta manda o navegador apagá-lo.
            headers = {"set-cookie": _expired_session_cookie(settings)}
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Você não está logado.", headers=headers)

    user, renewed = found
    if renewed:
        # Prazo renovado no banco: grava e manda o cookie de novo, com a validade renovada.
        # (O FastAPI junta este cookie à resposta quando a rota devolve dados, como a /me;
        # uma rota que devolva um Response pronto teria de copiá-lo.)
        await db.commit()
        user_sessions.set_session_cookie(response, token, settings)
    return user


def _expired_session_cookie(settings: Settings) -> str:
    """O cabeçalho Set-Cookie que apaga o cookie da sessão (usado nas respostas de erro)."""
    response = Response()
    user_sessions.clear_session_cookie(response, settings)
    return response.headers["set-cookie"]


class UserResponse(BaseModel):
    """Dados da conta logada."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str | None


@router.get("/me", responses={401: {"description": "Ninguém logado"}})
async def me(user: Annotated[User, Depends(get_current_user)]) -> UserResponse:
    """Quem está logado. É o auto-login: o front chama esta rota assim que a página abre."""
    return UserResponse.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    """Encerra a sessão: apaga-a do banco (qualquer cópia do cookie para de valer na hora) e
    manda o navegador apagar o cookie."""
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        await user_sessions.delete_session(db, token)
        await db.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    user_sessions.clear_session_cookie(response, settings)
    return response
