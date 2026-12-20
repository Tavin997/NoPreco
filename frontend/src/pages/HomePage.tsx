// Página inicial (rota /), para quem usa o sistema.
// Mostra o botão "Entrar com Google" ou, com alguém logado, o nome e o botão "Sair".
// As telas de verdade (cadastrar um produto, acompanhar os preços) chegam na etapa 6.
import { useEffect, useState } from 'react'
import {
  clearLoginError,
  fetchSession,
  LOGIN_URL,
  loginErrorMessage,
  logout,
  type Session,
} from '../auth.ts'

function HomePage() {
  const [session, setSession] = useState<Session>({ kind: 'loading' })
  // Aviso no topo da página: o motivo de um login que deu errado, ou uma falha ao sair.
  const [notice, setNotice] = useState<string | null>(loginErrorMessage)
  const [loggingOut, setLoggingOut] = useState(false)

  useEffect(() => {
    clearLoginError()
    // "ignore" descarta a resposta se a página já tiver sido fechada.
    let ignore = false
    fetchSession().then((result) => {
      if (!ignore) setSession(result)
    })
    return () => {
      ignore = true
    }
  }, [])

  async function handleLogout() {
    setLoggingOut(true)
    if (await logout()) {
      setSession({ kind: 'logged-out' })
      setNotice(null)
    } else {
      setNotice('Não foi possível sair. Tente de novo.')
    }
    setLoggingOut(false)
  }

  return (
    <main>
      <h1>NoPreco</h1>
      <p className="subtitle">
        Acompanhe o preço dos produtos que você quer comprar e receba um e-mail quando ele subir
        ou cair.
      </p>

      {notice && (
        <p className="notice" role="alert">
          {notice}
        </p>
      )}

      {session.kind === 'loading' && <p>Carregando…</p>}

      {session.kind === 'logged-out' && (
        <>
          <p>Entre com a sua conta Google para começar.</p>
          <a className="button" href={LOGIN_URL}>
            Entrar com Google
          </a>
        </>
      )}

      {session.kind === 'logged-in' && (
        <>
          <p>
            Olá, <strong>{session.user.name ?? session.user.email}</strong>!
          </p>
          <p className="muted">Os avisos de preço vão para {session.user.email}.</p>
          <p>🚧 Em construção: em breve você vai poder cadastrar aqui o link de um produto.</p>
          <button type="button" onClick={handleLogout} disabled={loggingOut}>
            Sair
          </button>
        </>
      )}

      {session.kind === 'unreachable' && (
        <p className="notice" role="alert">
          Não consegui falar com a API. Veja o <a href="/health">status do sistema</a>.
        </p>
      )}
    </main>
  )
}

export default HomePage
