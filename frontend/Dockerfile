# Imagem do frontend do NoPreco para DESENVOLVIMENTO (servidor do Vite).
# Como servir o frontend em produção ainda vai ser decidido.
FROM node:24-alpine

WORKDIR /app

# Tudo roda com o usuário "node", que já existe na imagem oficial e não tem poderes de root.
# A pasta /app passa a ser dele, para o Vite conseguir gravar o próprio cache em node_modules/.vite.
RUN chown node:node /app
USER node

# 1) Primeiro só as dependências. Esta etapa fica em cache enquanto o package-lock.json
#    não mudar, então mudar o código não obriga a baixar tudo de novo.
#    "npm ci" instala exatamente as versões do package-lock.json.
COPY --chown=node:node package.json package-lock.json ./
RUN npm ci && npm cache clean --force

# 2) Depois o resto do projeto.
COPY --chown=node:node . .

EXPOSE 5173

# --host 0.0.0.0: aceita conexões vindas de fora do container (o Docker repassa a porta 5173).
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
