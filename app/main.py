"""Aplicação FastAPI do NoPreco."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Response, status
from pydantic import BaseModel

from app.config import get_settings
from app.db import check_database, dispose_engine


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Roda ao ligar e ao desligar a API."""
    # Ao ligar: valida as configurações logo de início. Se faltar algo, a API nem sobe.
    get_settings()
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
