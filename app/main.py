"""Aplicação FastAPI do NoPreco."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Response, status
from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware

from app.auth import LOGIN_COOKIE, LOGIN_COOKIE_MAX_AGE_SECONDS
from app.auth import router as auth_router
from app.config import get_settings
from app.db import check_database, dispose_engine

# Lê e valida as configurações logo ao carregar a API: se faltar algo (como a
# SESSION_SECRET_KEY), a API nem sobe, e o erro diz o que falta.
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Roda ao ligar e ao desligar a API."""
    yield
    # Ao desligar: fecha as conexões com o banco.
    await dispose_engine()


app = FastAPI(
    title="NoPreco API",
    version="0.1.0",
    lifespan=lifespan,
    # Tudo da API fica sob /api, inclusive a documentação interativa.
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)

# Cookie assinado (itsdangerous) usado só durante o login com o Google: a Authlib guarda nele
# o state, o nonce e o código do PKCE entre a ida ao Google e a volta. A sessão de quem está
# logado fica no banco (app/user_sessions.py). O cookie é HttpOnly (o JavaScript da página
# não consegue lê-lo) e SameSite=Lax (o navegador não o envia em formulários nem em chamadas
# em segundo plano que partam de outros sites, mas o envia na volta do Google, que é uma
# navegação normal).
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret_key.get_secret_value(),
    session_cookie=LOGIN_COOKIE,
    max_age=LOGIN_COOKIE_MAX_AGE_SECONDS,
    same_site="lax",
    # Secure (cookie só trafega por HTTPS) quando o site estiver em HTTPS, como em produção.
    https_only=settings.public_url.startswith("https://"),
)

app.include_router(auth_router)


class HealthResponse(BaseModel):
    """Formato da resposta da rota de saúde."""

    status: Literal["ok", "error"]
    database: Literal["ok", "unreachable"]


@app.get(
    "/api/health",
    response_model=HealthResponse,
    responses={503: {"model": HealthResponse, "description": "Banco de dados indisponível"}},
)
async def health(
    response: Response,
    database_ok: Annotated[bool, Depends(check_database)],
) -> HealthResponse:
    """Informa se a API está no ar e se consegue falar com o banco de dados."""
    if database_ok:
        return HealthResponse(status="ok", database="ok")
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(status="error", database="unreachable")
