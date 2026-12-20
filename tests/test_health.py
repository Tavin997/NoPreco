"""Testes da rota de saúde (GET /api/health).

O banco é simulado: trocamos a função check_database por uma que devolve o resultado
que queremos testar. Assim os testes não dependem do PostgreSQL estar rodando.
"""

from httpx import ASGITransport, AsyncClient, Response

from app.db import check_database
from app.main import app


async def get_health(database_ok: bool) -> Response:
    """Chama GET /api/health fingindo que o banco está (ou não) respondendo."""
    app.dependency_overrides[check_database] = lambda: database_ok
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get("/api/health")
    finally:
        app.dependency_overrides.clear()


async def test_health_is_ok_when_database_responds() -> None:
    response = await get_health(database_ok=True)

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


async def test_health_returns_503_when_database_is_down() -> None:
    response = await get_health(database_ok=False)

    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unreachable"}
