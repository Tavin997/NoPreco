# Imagem da API do NoPreco (FastAPI + uv).
FROM python:3.14-slim

# uv: copiado da imagem oficial, na mesma versão usada no projeto.
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /uvx /bin/

# UV_COMPILE_BYTECODE: pré-compila as bibliotecas (a API inicia mais rápido).
# UV_NO_CACHE: não deixa o cache de downloads do uv dentro da imagem.
# UV_PYTHON_DOWNLOADS=0: usa o Python desta imagem, sem baixar outro.
# PATH: os programas do ambiente virtual (uvicorn etc.) ficam disponíveis direto.
ENV UV_COMPILE_BYTECODE=1 \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=0 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# 1) Primeiro só as dependências. Esta etapa fica em cache enquanto o uv.lock não mudar,
#    então mudar o código não obriga a baixar tudo de novo.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# 2) Depois o código da aplicação.
COPY app ./app

# Roda sem privilégios de root: se alguém explorar uma falha da API, tem menos poder.
RUN useradd --create-home --shell /usr/sbin/nologin nopreco
USER nopreco

EXPOSE 8000

# "exec" faz o uvicorn receber direto os sinais de parada do Docker (desliga de forma limpa).
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"${API_PORT:-8000}\" --log-level \"${LOG_LEVEL:-info}\""]
