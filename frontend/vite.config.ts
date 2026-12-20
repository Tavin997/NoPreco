import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Para onde o servidor do Vite repassa as chamadas que começam com /api.
// Na máquina, a API está em localhost:8000. No container, o docker-compose.yml
// define API_PROXY_TARGET=http://api:8000 ("api" é o nome do serviço na rede do Docker).
const apiTarget = process.env.API_PROXY_TARGET ?? 'http://localhost:8000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // Se a porta 5173 estiver ocupada, falha em vez de escolher outra:
    // o Docker publica exatamente a 5173.
    strictPort: true,
    proxy: {
      // O navegador chama /api/... no mesmo endereço da página (localhost:5173)
      // e o Vite repassa para a API. Sem isso, a página e a API teriam endereços
      // diferentes, e o navegador bloquearia as chamadas (a menos que a API liberasse, via CORS).
      '/api': apiTarget,
    },
  },
})
