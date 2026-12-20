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
- Frontend em **[React](https://react.dev/)** + **TypeScript** com **[Vite](https://vite.dev/)**, na pasta `frontend/`

## Preparando o ambiente

Pré-requisito: ter o [uv](https://docs.astral.sh/uv/getting-started/installation/) instalado. Se a máquina não tiver o Python 3.14, o uv baixa automaticamente.

```bash
git clone https://github.com/Tavin997/NoPreco.git
cd NoPreco
uv sync
```

O `uv sync` cria o ambiente virtual (`.venv/`) e instala exatamente as versões registradas no `uv.lock`.

Para rodar qualquer comando dentro do ambiente, use `uv run <comando>`, por exemplo `uv run pytest` para os testes.

## Variáveis de ambiente

As configurações ficam em arquivos `.local`, que **não vão para o Git**. Cada um tem um modelo `.example`, sem segredos, que vai para o Git:

| Arquivo (fica fora do Git) | Modelo (vai para o Git) | Uso |
|---|---|---|
| `.env.db.local` | `.env.db.example` | Banco de dados (arquivo único) |
| `.env.dev.local` | `.env.dev.example` | API em desenvolvimento |
| `.env.prod.local` | `.env.prod.example` | API em produção |

Para criar os arquivos a partir dos modelos:

```bash
cp .env.db.example .env.db.local       # e troque a senha (POSTGRES_PASSWORD)
cp .env.dev.example .env.dev.local
cp .env.prod.example .env.prod.local
```

A API escolhe entre `.env.dev.local` e `.env.prod.local` pela variável `APP_ENV` (padrão: `dev`). Os dados de conexão com o banco ela lê do `.env.db.local`, para que a senha do banco fique num lugar só.

## Rodando o projeto

O banco, a API e o frontend rodam em containers definidos no `docker-compose.yml`. Pré-requisito: Docker com Docker Compose.

```bash
docker compose up -d --build
```

| Serviço | Endereço | O que é |
|---|---|---|
| `frontend` | http://localhost:5173 | Página inicial do sistema (ainda em construção) |
| `frontend` | http://localhost:5173/health | Status da API e do banco de dados |
| `api` | http://localhost:8000/api/health | Saúde da API e da conexão com o banco |
| `api` | http://localhost:8000/api/docs | Documentação interativa da API |
| `db` | `localhost:5432` | PostgreSQL 18 |

Todos ficam acessíveis só da própria máquina. O frontend repassa para a API tudo o que começa com `/api` (proxy do Vite), então http://localhost:5173/api/docs também abre a documentação.

Em desenvolvimento, as mudanças aparecem sozinhas ao salvar um arquivo:

- `app/`: o container da API reinicia.
- `frontend/src/` e `frontend/public/`: o Vite atualiza a página no navegador.
- `frontend/package.json`, `frontend/index.html` e `frontend/vite.config.ts` ficam dentro da imagem: depois de mudá-los, rode `docker compose up -d --build frontend`.

Os dados do banco ficam num volume do Docker (`nopreco_pgdata`) e continuam lá quando o container é recriado.

Para parar: `docker compose down`.

> ⚠️ `docker compose down -v` também apaga o volume, ou seja, **todos os dados do banco**.

## Testes e verificações

API:

```bash
uv run pytest
```

Frontend (pré-requisito: Node.js 24), na pasta `frontend/`:

```bash
npm install      # instala as dependências na máquina (só na primeira vez)
npm run lint     # procura problemas no código (Oxlint)
npm run build    # confere os tipos (TypeScript) e gera a versão final em dist/
```
