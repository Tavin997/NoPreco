"""Testes da validação das configurações (app/config.py)."""

import pytest
from pydantic import ValidationError

from app.config import Settings


def make_settings(**values: object) -> Settings:
    """Monta as configurações só com o que o teste passar, sem ler os arquivos .env."""
    required = {
        "postgres_user": "usuario",
        "postgres_password": "senha",
        "postgres_db": "banco",
        "session_secret_key": "k" * 32,
    }
    return Settings(_env_file=None, **{**required, **values})


def test_short_session_secret_key_is_refused() -> None:
    with pytest.raises(ValidationError, match="pelo menos 32 caracteres"):
        make_settings(session_secret_key="curta")


def test_public_url_loses_the_trailing_slash() -> None:
    settings = make_settings(public_url="https://nopreco.example.com/")

    assert settings.public_url == "https://nopreco.example.com"


def test_public_url_must_start_with_http() -> None:
    with pytest.raises(ValidationError, match="http:// ou https://"):
        make_settings(public_url="localhost:5173")


def test_google_login_needs_both_credentials() -> None:
    assert not make_settings(google_client_id="id", google_client_secret="").google_login_enabled
    assert make_settings(google_client_id="id", google_client_secret="segredo").google_login_enabled
