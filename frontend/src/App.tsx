import type { ComponentType } from 'react'
import HealthPage from './pages/HealthPage.tsx'
import HomePage from './pages/HomePage.tsx'
import NotFoundPage from './pages/NotFoundPage.tsx'

// Rotas do frontend: cada endereço mostra uma página.
// A raiz (/) é para quem usa o sistema; /health é a página técnica de status.
// Por enquanto sem biblioteca de rotas: a escolha fica para quando houver mais telas (etapa 6).
const ROUTES: Partial<Record<string, ComponentType>> = {
  '/': HomePage,
  '/health': HealthPage,
}

function App() {
  // Ignora a barra no final do endereço: /health/ vale o mesmo que /health.
  const path = window.location.pathname.replace(/\/+$/, '') || '/'
  const Page = ROUTES[path] ?? NotFoundPage
  return <Page />
}

export default App
