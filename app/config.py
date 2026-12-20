"""Configurações da API, lidas das variáveis de ambiente e dos arquivos .env.*.local."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

# Raiz do projeto (a pasta acima de app/).
BASE_DIR = Path(__file__).resolve().parent.parent

# O ambiente decide qual arquivo da API é lido: .env.dev.local ou .env.prod.local.
APP_ENV = os.getenv("APP_ENV", "dev")


class Settings(BaseSettings):
    """Todas as configurações da API num só lugar, já validadas e com os tipos certos.

    Ordem de prioridade: variáveis de ambiente reais (ex.: definidas pelo Docker)
    > arquivos .env.*.local > valores padrão abaixo.
    """

    model_config = SettingsConfigDict(
        # Conexão do banco (arquivo único) + variáveis da API do ambiente escolhido.
        # Arquivos que não existem são ignorados: no container, as variáveis vêm do Docker.
        env_file=(BASE_DIR / ".env.db.local", BASE_DIR / f".env.{APP_ENV}.local"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["dev", "prod"] = "dev"

    # --- Banco de dados (.env.db.local) ---
    postgres_user: str
    # SecretStr esconde o valor em logs e prints: aparece como '**********'.
    postgres_password: SecretStr
    postgres_db: str
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    # --- Servidor (.env.dev.local / .env.prod.local) ---
    api_port: int = 8000
    log_level: Literal["debug", "info", "warning", "error"] = "info"

    # --- Monitoramento de preços ---
    check_interval_minutes: int = 720
    scraper_timeout_seconds: int = 10

    # --- E-mail (SMTP), usado na etapa de notificações ---
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_from: str = ""

    @property
    def database_url(self) -> URL:
        """Endereço de conexão do SQLAlchemy (driver asyncpg), montado a partir das partes.

        O URL.create cuida de caracteres especiais na senha, e ao imprimir o endereço
        a senha aparece como '***'.
        """
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    """Lê as configurações uma vez só e reaproveita nas chamadas seguintes."""
    return Settings()
