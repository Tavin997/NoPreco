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
cp .env.dev.example .env.dev.local     # e preencha SESSION_SECRET_KEY (veja abaixo)
cp .env.prod.example .env.prod.local   # e preencha SESSION_SECRET_KEY, com outro valor
```

A API escolhe entre `.env.dev.local` e `.env.prod.local` pela variável `APP_ENV` (padrão: `dev`). Os dados de conexão com o banco ela lê do `.env.db.local`, para que a senha do banco fique num lugar só.

A `SESSION_SECRET_KEY` é obrigatória: ela assina o cookie temporário do login com o Google (que guarda, por até 10 minutos, os códigos de segurança entre a ida ao Google e a volta), e sem ela a API não sobe. Use um valor aleatório com pelo menos 32 caracteres, diferente em cada arquivo:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

As credenciais do Google (`GOOGLE_CLIENT_ID` e `GOOGLE_CLIENT_SECRET`) podem ficar vazias: a API funciona, só o login fica desligado. Veja como obtê-las em "Login com o Google".

## Rodando o projeto

O banco, a API e o frontend rodam em containers definidos no `docker-compose.yml`. Pré-requisito: Docker com Docker Compose.

```bash
docker compose up -d --build
uv run alembic upgrade head    # cria ou atualiza as tabelas (veja "Banco de dados e migrações")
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

## Banco de dados e migrações

A estrutura do banco (tabelas e colunas) é criada e atualizada pelo [Alembic](https://alembic.sqlalchemy.org/). Cada mudança é uma **migração**: um arquivo em `migrations/versions/`, versionado no Git, que sabe aplicar a mudança e também desfazê-la. Com o container do banco no ar, rode da sua máquina:

```bash
uv run alembic upgrade head    # aplica as migrações que faltam
```

Rode esse comando depois do primeiro `docker compose up` e sempre que chegarem migrações novas (por exemplo, depois de um `git pull`). A conexão vem do `.env.db.local`, como na API.

| Tabela | O que guarda |
|---|---|
| `users` | Contas de quem usa o sistema, criadas no primeiro login com o Google |
| `user_sessions` | Sessões abertas: uma por login, em cada navegador ou aparelho (veja "Sessões e auto-login") |

Para mudar a estrutura, altere os modelos em `app/models.py` e gere a migração:

```bash
uv run alembic revision --autogenerate -m "descrição da mudança"
```

**Revise o arquivo gerado antes de aplicar.** Renomear uma coluna, por exemplo, aparece como "apagar uma coluna e criar outra", o que perderia os dados. Outros comandos (desfazer a última migração, ver o histórico) estão em `migrations/README`.

## Login com o Google

Por enquanto, quem usa o sistema entra com a própria conta Google, sem cadastro com senha (uma autenticação própria do NoPreço virá mais adiante). O botão "Continuar com o Google" da página inicial leva ao Google, que devolve a pessoa para a API (`/api/auth/callback`). A API confere a resposta, cria a conta no primeiro login (tabela `users`) e abre uma sessão (tabela `user_sessions`). Só são aceitas contas Google com o e-mail verificado.

| Rota | O que faz |
|---|---|
| `GET /api/auth/login` | Manda o navegador para o login do Google |
| `GET /api/auth/callback` | Volta do Google: confere tudo e abre a sessão |
| `GET /api/auth/me` | Auto-login: diz quem está logado, conferindo a sessão no banco (401 se ninguém) |
| `POST /api/auth/logout` | Encerra a sessão (ela é apagada do banco) |

Para o login funcionar, crie um cliente OAuth no Google Cloud (é gratuito). Os nomes abaixo são os do console em inglês:

1. Abra a [Google Auth Platform](https://console.cloud.google.com/auth/overview), crie um projeto (se ainda não houver) e clique em **Get started**. Preencha:
   - **App information**: o nome do app (`NoPreco`) e o e-mail de suporte (o seu).
   - **Audience** (público): **External**. Não escolha **Personal**: esse tipo só deixa entrar a conta que criou o app e não pode ser mudado depois.
   - **Contact information**: o seu e-mail, para os avisos do Google sobre o projeto.

   O app começa no modo de teste (**Testing**). Como o NoPreco só pede nome, e-mail e foto de perfil (escopos `openid`, `email` e `profile`), qualquer conta Google consegue entrar mesmo nesse modo, sem lista de usuários de teste.
2. Em **Clients**, crie um cliente do tipo **Web application**, com o URI de redirecionamento autorizado (*Authorized redirect URI*) `http://localhost:5173/api/auth/callback`.
3. Copie o **Client ID** e o **Client secret** para `GOOGLE_CLIENT_ID` e `GOOGLE_CLIENT_SECRET` no `.env.dev.local`. **O secret só aparece uma vez**, logo após a criação; se ele se perder, é preciso gerar outro.
4. Recrie o container da API para ele ler os valores novos: `docker compose up -d --force-recreate api`.

O Google apaga automaticamente clientes OAuth que ficam 6 meses sem uso.

### Sessões e auto-login

Depois do login, o navegador guarda um cookie (`nopreco_session`) com um código sorteado pela API. O banco guarda só a "impressão digital" desse código (um hash SHA-256), nunca o código em si: quem copiar o banco não consegue usar as sessões. Ao abrir o site, a página pergunta à API quem está logado (`GET /api/auth/me`); se o cookie corresponder a uma sessão válida, a pessoa entra direto, sem passar pelo Google de novo.

- Cada login, em cada navegador ou aparelho, abre a própria sessão: várias pessoas (e a mesma pessoa em vários aparelhos) ficam logadas ao mesmo tempo.
- A sessão vence depois de 30 dias sem uso. Cada visita renova o prazo, e essa renovação é gravada no banco no máximo uma vez por dia.
- "Sair" apaga a sessão do banco: o cookie, e qualquer cópia dele, deixa de valer na hora.
- O cookie é `HttpOnly` (o JavaScript da página não consegue lê-lo) e `SameSite=Lax` (não vai junto em formulários e chamadas que partam de outros sites); com o site em HTTPS, também é `Secure`.

## Testes e verificações

API:

```bash
uv run pytest
```

Os testes que usam banco rodam num banco separado, o `nopreco_test`, que é apagado e recriado a cada execução no mesmo container do PostgreSQL. Seus dados de desenvolvimento não são tocados. Para esses testes, o banco precisa estar no ar (`docker compose up -d db`).

Nos testes do login, o Google é simulado com a biblioteca [respx](https://lundberg.github.io/respx/): ela responde no lugar do Google, com tokens assinados por uma chave de teste. Os testes não usam a internet nem as credenciais de verdade.

Frontend (pré-requisito: Node.js 24), na pasta `frontend/`:

```bash
npm install      # instala as dependências na máquina (só na primeira vez)
npm run lint     # procura problemas no código (Oxlint)
npm run build    # confere os tipos (TypeScript) e gera a versão final em dist/
```
