# NoPreco

Aplicação web que monitora preços de produtos: você cadastra o link de um produto e recebe um e-mail quando o preço sobe ou cai.

> 🚧 Em desenvolvimento.

## Stack

- **Python 3.14** com **[FastAPI](https://fastapi.tiangolo.com/)** (API) e **[Uvicorn](https://www.uvicorn.org/)** (servidor)
- **[httpx](https://www.python-httpx.org/)** + **[Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/)** para o web scraping
- **PostgreSQL 18** (em Docker) com **[SQLAlchemy](https://www.sqlalchemy.org/)** (async, driver [asyncpg](https://github.com/MagicStack/asyncpg)) e **[Alembic](https://alembic.sqlalchemy.org/)** para as migrações
- **[APScheduler](https://apscheduler.readthedocs.io/)** para checar os preços periodicamente
- **E-mail via SMTP** para as notificações
- **[uv](https://docs.astral.sh/uv/)** para gerenciar o ambiente e as dependências
- **[pytest](https://docs.pytest.org/)** para os testes

## Preparando o ambiente

Pré-requisito: ter o [uv](https://docs.astral.sh/uv/getting-started/installation/) instalado. Se a máquina não tiver o Python 3.14, o uv baixa automaticamente.

```bash
git clone https://github.com/Tavin997/NoPreco.git
cd NoPreco
uv sync
```

O `uv sync` cria o ambiente virtual (`.venv/`) e instala exatamente as versões registradas no `uv.lock`.

Para rodar qualquer comando dentro do ambiente, use `uv run <comando>`, por exemplo `uv run pytest` para os testes.

## Banco de dados

O PostgreSQL roda num container definido no `docker-compose.yml`. Pré-requisito: Docker com Docker Compose.

As configurações do banco ficam em arquivos separados por ambiente, criados a partir dos modelos:

| Ambiente | Arquivo (fica fora do Git) | Modelo (vai para o Git) |
|---|---|---|
| Desenvolvimento | `.env.db.dev` | `.env.db.dev.example` |
| Produção | `.env.db.prod` | `.env.db.prod.example` |

1. Crie o arquivo do ambiente a partir do modelo e troque a senha (`POSTGRES_PASSWORD`):

   ```bash
   cp .env.db.dev.example .env.db.dev
   ```

2. Suba o banco:

   ```bash
   docker compose up -d
   ```

   Por padrão é usado o `.env.db.dev`. Para usar o de produção: `APP_ENV=prod docker compose up -d`.

O banco fica disponível só para a própria máquina, em `localhost:5432`. Os dados ficam num volume do Docker (`nopreco_pgdata`) e continuam lá quando o container é recriado.

Para parar: `docker compose down`.

> ⚠️ `docker compose down -v` também apaga o volume, ou seja, **todos os dados do banco**.
