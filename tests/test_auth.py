"""Testes do login com o Google (rotas /api/auth/*).

O Google é simulado: a biblioteca respx intercepta as chamadas HTTP que a API faria ao
Google e responde no lugar dele. O "Google de mentira" tem a própria chave RSA e assina os
ID tokens com ela, então a API valida tudo de verdade (state, PKCE, assinatura, nonce),
sem internet. Qualquer chamada a um endereço não simulado falha: nada escapa para a rede.
"""

import base64
import hashlib
import json
import time
from collections.abc import Iterator
from urllib.parse import parse_qs

import httpx
import pytest
import respx
from joserfc import jwt
from joserfc.jwk import RSAKey
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import GOOGLE_DISCOVERY_URL, SESSION_COOKIE
from app.config import get_settings
from app.main import app
from app.models import User

SETTINGS = get_settings()  # as configurações de teste, definidas no conftest.py
SITE = SETTINGS.public_url
CALLBACK_URL = f"{SITE}/api/auth/callback"

# O que o Google publica no endereço de "descoberta" (GOOGLE_DISCOVERY_URL).
GOOGLE_METADATA = {
    "issuer": "https://accounts.google.com",
    "authorization_endpoint": "https://accounts.google.com/o/oauth2/v2/auth",
    "token_endpoint": "https://oauth2.googleapis.com/token",
    "jwks_uri": "https://www.googleapis.com/oauth2/v3/certs",
    "response_types_supported": ["code"],
    "subject_types_supported": ["public"],
    "id_token_signing_alg_values_supported": ["RS256"],
    "scopes_supported": ["openid", "email", "profile"],
    "token_endpoint_auth_methods_supported": ["client_secret_post", "client_secret_basic"],
    "code_challenge_methods_supported": ["plain", "S256"],
}

# A chave do "Google de mentira" (a pública vai para o jwks_uri) e outra, de um impostor.
KEY_PARAMETERS = {"kid": "fake-google-key", "alg": "RS256", "use": "sig"}
GOOGLE_KEY = RSAKey.generate_key(2048, parameters=KEY_PARAMETERS)
IMPOSTOR_KEY = RSAKey.generate_key(2048, parameters=KEY_PARAMETERS)


class FakeGoogle:
    """Faz o papel do Google: a descoberta, as chaves públicas e a troca do código."""

    def __init__(self, router: respx.MockRouter) -> None:
        # Quem é a pessoa entrando. Os testes mudam isto antes do login, se precisarem.
        self.claims: dict[str, object] = {
            "sub": "google-123",
            "email": "ana@example.com",
            "email_verified": True,
            "name": "Ana",
        }
        self.signing_key = GOOGLE_KEY
        # O Google real copia o nonce do pedido de login para dentro do ID token.
        self.nonce: str | None = None
        # Os pedidos de troca do código que a API fez.
        self.token_requests: list[httpx.Request] = []

        router.get(GOOGLE_DISCOVERY_URL).respond(json=GOOGLE_METADATA)
        router.get(GOOGLE_METADATA["jwks_uri"]).respond(
            json={"keys": [GOOGLE_KEY.as_dict(private=False)]}
        )
        router.post(GOOGLE_METADATA["token_endpoint"]).mock(side_effect=self._exchange_code)

    def _exchange_code(self, request: httpx.Request) -> httpx.Response:
        """Troca o código pelos tokens, devolvendo um ID token assinado."""
        self.token_requests.append(request)
        now = int(time.time())
        claims = {
            "iss": GOOGLE_METADATA["issuer"],
            "aud": SETTINGS.google_client_id,
            "iat": now,
            "exp": now + 3600,
            "nonce": self.nonce,
            **self.claims,
        }
        id_token = jwt.encode({"alg": "RS256", "kid": "fake-google-key"}, claims, self.signing_key)
        return httpx.Response(
            200,
            json={
                "access_token": "fake-access-token",
                "expires_in": 3599,
                "token_type": "Bearer",
                "scope": "openid email profile",
                "id_token": id_token,
            },
        )


@pytest.fixture
def fake_google() -> Iterator[FakeGoogle]:
    # assert_all_called=False: nem todo teste chega a usar todos os endereços do Google.
    with respx.mock(assert_all_called=False) as router:
        yield FakeGoogle(router)


async def start_login(client: httpx.AsyncClient, google: FakeGoogle) -> dict[str, str]:
    """Clica em "Entrar com Google" e devolve os parâmetros que a API mandou para o Google."""
    response = await client.get("/api/auth/login")
    assert response.status_code == 302
    params = dict(httpx.URL(response.headers["location"]).params)
    google.nonce = params["nonce"]
    return params


async def finish_login(client: httpx.AsyncClient, state: str) -> httpx.Response:
    """Volta do Google para a API, como o navegador faz depois de a pessoa entrar."""
    return await client.get("/api/auth/callback", params={"state": state, "code": "fake-code"})


async def count_users(db_session: AsyncSession) -> int:
    return await db_session.scalar(select(func.count()).select_from(User))


async def test_me_without_login_returns_401(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/auth/me")

    assert response.status_code == 401


async def test_login_sends_the_browser_to_google_with_state_nonce_and_pkce(
    client: httpx.AsyncClient, fake_google: FakeGoogle
) -> None:
    response = await client.get("/api/auth/login")

    assert response.status_code == 302
    location = httpx.URL(response.headers["location"])
    assert f"{location.scheme}://{location.host}{location.path}" == (
        GOOGLE_METADATA["authorization_endpoint"]
    )
    params = location.params
    assert params["client_id"] == SETTINGS.google_client_id
    assert params["response_type"] == "code"
    assert params["scope"] == "openid email profile"
    assert params["redirect_uri"] == CALLBACK_URL
    assert params["code_challenge_method"] == "S256"
    for name in ("state", "nonce", "code_challenge"):
        assert len(params[name]) >= 20  # sorteados a cada login

    # O state, o nonce e o código do PKCE ficam guardados no cookie de sessão, protegido.
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "max-age=1209600" in cookie  # 14 dias
    assert "secure" not in cookie  # o site de desenvolvimento é http://localhost


async def test_first_login_creates_the_account_and_opens_the_session(
    client: httpx.AsyncClient, db_session: AsyncSession, fake_google: FakeGoogle
) -> None:
    params = await start_login(client, fake_google)
    response = await finish_login(client, params["state"])

    # Volta para a página inicial do site, já logado.
    assert response.status_code == 302
    assert response.headers["location"] == f"{SITE}/"

    user = await db_session.scalar(select(User).where(User.google_sub == "google-123"))
    assert user is not None
    assert (user.email, user.name) == ("ana@example.com", "Ana")

    me = await client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json() == {"id": user.id, "email": "ana@example.com", "name": "Ana"}


async def test_code_exchange_uses_pkce_and_the_client_secret(
    client: httpx.AsyncClient, fake_google: FakeGoogle
) -> None:
    params = await start_login(client, fake_google)
    await finish_login(client, params["state"])

    [request] = fake_google.token_requests
    form = {key: values[0] for key, values in parse_qs(request.content.decode()).items()}
    assert form["grant_type"] == "authorization_code"
    assert form["code"] == "fake-code"
    assert form["redirect_uri"] == CALLBACK_URL
    # PKCE: o código secreto enviado agora tem de bater com o "desafio" do início do login.
    digest = hashlib.sha256(form["code_verifier"].encode()).digest()
    assert base64.urlsafe_b64encode(digest).rstrip(b"=").decode() == params["code_challenge"]
    # A API se identifica para o Google com o ID e o segredo do cliente (HTTP Basic).
    credentials = base64.b64decode(request.headers["authorization"].removeprefix("Basic "))
    assert credentials.decode() == (
        f"{SETTINGS.google_client_id}:{SETTINGS.google_client_secret.get_secret_value()}"
    )


async def test_next_logins_update_email_and_name_without_duplicating_the_account(
    client: httpx.AsyncClient, db_session: AsyncSession, fake_google: FakeGoogle
) -> None:
    db_session.add(User(google_sub="google-123", email="antigo@example.com", name="Nome antigo"))
    await db_session.commit()

    params = await start_login(client, fake_google)
    await finish_login(client, params["state"])

    # populate_existing: relê do banco, em vez de usar a cópia que a sessão já tinha.
    users = (await db_session.scalars(select(User).execution_options(populate_existing=True))).all()
    assert [(user.google_sub, user.email, user.name) for user in users] == [
        ("google-123", "ana@example.com", "Ana")
    ]


async def test_account_with_unverified_email_is_refused(
    client: httpx.AsyncClient, db_session: AsyncSession, fake_google: FakeGoogle
) -> None:
    fake_google.claims["email_verified"] = False

    params = await start_login(client, fake_google)
    response = await finish_login(client, params["state"])

    assert response.headers["location"] == f"{SITE}/?login_error=unverified_email"
    assert await count_users(db_session) == 0
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_callback_with_forged_state_is_refused(
    client: httpx.AsyncClient, db_session: AsyncSession, fake_google: FakeGoogle
) -> None:
    await start_login(client, fake_google)
    response = await finish_login(client, state="state-forjado")

    assert response.headers["location"] == f"{SITE}/?login_error=failed"
    assert fake_google.token_requests == []  # o código nem chegou a ser trocado
    assert await count_users(db_session) == 0


async def test_callback_without_starting_the_login_is_refused(
    client: httpx.AsyncClient, fake_google: FakeGoogle
) -> None:
    # Ex.: um link de volta montado por outra pessoa. Sem o cookie do início do login, não
    # existe state guardado para conferir.
    response = await finish_login(client, state="qualquer-state")

    assert response.headers["location"] == f"{SITE}/?login_error=failed"
    assert fake_google.token_requests == []


async def test_cancelled_login_goes_back_to_the_site_with_a_reason(
    client: httpx.AsyncClient, fake_google: FakeGoogle
) -> None:
    params = await start_login(client, fake_google)
    # O que o Google manda quando a pessoa clica em "Cancelar".
    response = await client.get(
        "/api/auth/callback", params={"state": params["state"], "error": "access_denied"}
    )

    assert response.headers["location"] == f"{SITE}/?login_error=cancelled"


async def test_id_token_with_wrong_nonce_is_refused(
    client: httpx.AsyncClient, db_session: AsyncSession, fake_google: FakeGoogle
) -> None:
    params = await start_login(client, fake_google)
    fake_google.nonce = "nonce-de-outro-login"  # ex.: um ID token antigo sendo reaproveitado

    response = await finish_login(client, params["state"])

    assert response.headers["location"] == f"{SITE}/?login_error=failed"
    assert await count_users(db_session) == 0


async def test_id_token_signed_with_another_key_is_refused(
    client: httpx.AsyncClient, db_session: AsyncSession, fake_google: FakeGoogle
) -> None:
    fake_google.signing_key = IMPOSTOR_KEY  # alguém tentando se passar pelo Google

    params = await start_login(client, fake_google)
    response = await finish_login(client, params["state"])

    assert response.headers["location"] == f"{SITE}/?login_error=failed"
    assert await count_users(db_session) == 0


async def test_logout_ends_the_session(
    client: httpx.AsyncClient, fake_google: FakeGoogle
) -> None:
    params = await start_login(client, fake_google)
    await finish_login(client, params["state"])
    assert (await client.get("/api/auth/me")).status_code == 200

    response = await client.post("/api/auth/logout")

    assert response.status_code == 204
    # A resposta manda o navegador apagar o cookie (data de validade no passado).
    assert "expires=Thu, 01 Jan 1970" in response.headers["set-cookie"]
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_forged_session_cookie_is_ignored(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    user = User(google_sub="google-123", email="ana@example.com")
    db_session.add(user)
    await db_session.commit()

    # Um cookie montado à mão dizendo "sou a conta da Ana", mas sem a assinatura certa.
    content = base64.b64encode(json.dumps({"user_id": user.id}).encode()).decode()
    client.cookies.set(SESSION_COOKIE, f"{content}.AAAAAA.assinatura-falsa")

    assert (await client.get("/api/auth/me")).status_code == 401


async def test_login_without_google_credentials_goes_back_with_a_reason(
    client: httpx.AsyncClient,
) -> None:
    # As credenciais vazias, como antes de criar o cliente OAuth no Google Cloud.
    settings = SETTINGS.model_copy(update={"google_client_id": ""})
    app.dependency_overrides[get_settings] = lambda: settings

    response = await client.get("/api/auth/login")

    assert response.status_code == 302
    assert response.headers["location"] == f"{SITE}/?login_error=not_configured"
