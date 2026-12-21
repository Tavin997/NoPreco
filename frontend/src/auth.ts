// Conversa com as rotas de login da API (/api/auth/*).

// Formato da resposta de GET /api/auth/me (o mesmo UserResponse da API).
export type User = {
  id: number
  email: string
  name: string | null
}

// Situação do login: carregando, alguém logado, ninguém logado ou API inacessível.
export type Session =
  | { kind: 'loading' }
  | { kind: 'logged-in'; user: User }
  | { kind: 'logged-out' }
  | { kind: 'unreachable' }

// O login é uma troca de página, e não uma chamada fetch: a API manda o navegador para o
// Google, e o Google o devolve para a API, que por fim o traz de volta à página inicial.
export const LOGIN_URL = '/api/auth/login'

// Mensagens para os motivos que a API devolve em ?login_error=... quando o login dá errado.
const LOGIN_ERRORS: Record<string, string> = {
  cancelled: 'O login com o Google foi cancelado.',
  unverified_email:
    'O e-mail da sua conta Google ainda não foi verificado. Verifique-o no Google e tente de novo.',
  not_configured: 'O login com o Google ainda não foi configurado no servidor.',
  failed: 'Não foi possível entrar com o Google. Tente de novo.',
}

// Mensagem para o ?login_error=... do endereço atual (null se não houver erro).
export function loginErrorMessage(): string | null {
  const reason = new URLSearchParams(window.location.search).get('login_error')
  if (reason === null) return null
  return LOGIN_ERRORS[reason] ?? LOGIN_ERRORS.failed
}

// Tira o ?login_error=... do endereço, para a mensagem não voltar ao recarregar a página.
export function clearLoginError(): void {
  const url = new URL(window.location.href)
  if (!url.searchParams.has('login_error')) return
  url.searchParams.delete('login_error')
  window.history.replaceState(null, '', url)
}

// Auto-login: pergunta à API quem está logado. O navegador manda sozinho o cookie da sessão
// (o JavaScript não consegue lê-lo, por ser HttpOnly), e a API confere no banco se a sessão
// ainda vale. Se valer, a pessoa entra direto, sem passar pelo Google.
export async function fetchSession(): Promise<Exclude<Session, { kind: 'loading' }>> {
  try {
    const response = await fetch('/api/auth/me')
    if (response.status === 200) {
      return { kind: 'logged-in', user: (await response.json()) as User }
    }
    if (response.status === 401) return { kind: 'logged-out' }
    // Outro código (ex.: 502, quando o Vite não consegue falar com a API).
    return { kind: 'unreachable' }
  } catch {
    return { kind: 'unreachable' }
  }
}

// Encerra a sessão: a API a apaga do banco e manda o navegador apagar o cookie. Devolve true
// se deu certo.
export async function logout(): Promise<boolean> {
  try {
    const response = await fetch('/api/auth/logout', { method: 'POST' })
    return response.ok
  } catch {
    return false
  }
}
