// Página inicial (rota /), para quem usa o sistema.
// Sem login: a tela de entrada, com o botão "Continuar com o Google".
// Com login: o cabeçalho com o logo e a conta, e as boas-vindas.
// As telas de produtos (cadastrar um link, acompanhar os preços) chegam na etapa 6.
import { useEffect, useState, type ReactNode } from 'react'
import {
  clearLoginError,
  fetchSession,
  loginErrorMessage,
  logout,
  type Session,
  type User,
} from '../auth.ts'
import GoogleSignInButton from '../components/GoogleSignInButton.tsx'
import { AlertIcon, CheckIcon, LockIcon, MailIcon, TagIcon } from '../components/icons.tsx'
import Logo from '../components/Logo.tsx'
import './HomePage.css'

function HomePage() {
  const [session, setSession] = useState<Session>({ kind: 'loading' })
  // Aviso em destaque: o motivo de um login que deu errado, ou uma falha ao sair.
  const [notice, setNotice] = useState<string | null>(loginErrorMessage)
  const [loggingOut, setLoggingOut] = useState(false)

  useEffect(() => {
    clearLoginError()
    // Auto-login: assim que a página abre, pergunta à API se este navegador já tem uma sessão.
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
    <div className="home">
      {session.kind === 'loading' && <LoadingScreen />}
      {session.kind === 'logged-in' && (
        <SignedInScreen
          user={session.user}
          notice={notice}
          loggingOut={loggingOut}
          onLogout={handleLogout}
        />
      )}
      {(session.kind === 'logged-out' || session.kind === 'unreachable') && (
        <SignInScreen notice={notice} serverUnreachable={session.kind === 'unreachable'} />
      )}
    </div>
  )
}

// Enquanto a página pergunta à API quem está logado. O CSS só mostra o spinner se a resposta
// demorar mais de 0,4 s: quando ela é rápida, a tela não pisca.
function LoadingScreen() {
  return (
    <div className="loading" role="status">
      <span className="loading__spinner" aria-hidden="true" />
      <span className="visually-hidden">Carregando…</span>
    </div>
  )
}

// O que o NoPreço faz, em três passos (no lado escuro da tela de entrada).
const STEPS = [
  'Cadastre o link do produto que você quer comprar.',
  'O preço é conferido por nós, sem você precisar entrar na loja.',
  'Quando ele subir ou cair, você recebe um e-mail com a variação em %.',
]

function SignInScreen({
  notice,
  serverUnreachable,
}: {
  notice: string | null
  serverUnreachable: boolean
}) {
  return (
    <div className="signin">
      <aside className="signin-brand">
        <Logo className="signin-brand__logo" />
        <div className="signin-brand__content">
          <p className="signin-brand__title">
            Compre na <span>hora certa</span>.
          </p>
          <p className="signin-brand__text">
            Diga qual produto você quer, e o NoPreço fica de olho no preço por você.
          </p>
          <ul className="signin-brand__steps">
            {STEPS.map((step) => (
              <li key={step}>
                <CheckIcon />
                {step}
              </li>
            ))}
          </ul>
          <PriceAlertExample />
        </div>
      </aside>

      <main className="signin-main">
        <div className="signin-card">
          <div className="signin-card__heading">
            <h1>Entre na sua conta</h1>
            <p>Use a sua conta Google: é rápido, e você não precisa criar mais uma senha.</p>
          </div>

          {notice && <Alert>{notice}</Alert>}

          {serverUnreachable ? (
            <>
              <Alert>Não foi possível conectar ao NoPreço agora. Tente de novo em alguns instantes.</Alert>
              <button
                type="button"
                className="signin-card__retry"
                onClick={() => window.location.reload()}
              >
                Tentar de novo
              </button>
            </>
          ) : (
            <>
              <GoogleSignInButton />
              <p className="signin-card__hint">
                Primeiro acesso? A sua conta é criada na hora, com o e-mail da sua conta Google.
              </p>
            </>
          )}

          <p className="signin-card__secure">
            <LockIcon />
            <span>O login é feito pelo Google: o NoPreço não vê nem guarda a sua senha.</span>
          </p>
        </div>
      </main>
    </div>
  )
}

// Ilustração: um aviso de preço de exemplo, com o gráfico do histórico caindo no fim.
// É só decoração, por isso fica escondida dos leitores de tela (aria-hidden).
function PriceAlertExample() {
  return (
    <div className="price-alert" aria-hidden="true">
      <div className="price-alert__header">
        <span className="price-alert__icon">
          <MailIcon />
        </span>
        <div>
          <div className="price-alert__title">O preço baixou!</div>
          <div className="price-alert__subtitle">Exemplo de aviso por e-mail</div>
        </div>
        <span className="price-alert__badge">−15%</span>
      </div>
      <p className="price-alert__product">Fone de ouvido Bluetooth</p>
      <p className="price-alert__prices">
        <s>R$ 299,90</s>
        <strong>R$ 254,90</strong>
      </p>
      <svg className="price-alert__chart" viewBox="0 0 300 70">
        <defs>
          <linearGradient id="price-alert-area" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#fc7700" stopOpacity="0.35" />
            <stop offset="1" stopColor="#fc7700" stopOpacity="0" />
          </linearGradient>
        </defs>
        <path
          d="M4 26 L40 20 L76 27 L112 17 L148 23 L184 15 L220 20 L256 48 L292 52 L292 70 L4 70 Z"
          fill="url(#price-alert-area)"
        />
        <polyline
          points="4,26 40,20 76,27 112,17 148,23 184,15 220,20 256,48 292,52"
          fill="none"
          stroke="#fc7700"
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx="292" cy="52" r="5" fill="#22c55e" stroke="#0b1220" strokeWidth="2" />
      </svg>
    </div>
  )
}

function SignedInScreen({
  user,
  notice,
  loggingOut,
  onLogout,
}: {
  user: User
  notice: string | null
  loggingOut: boolean
  onLogout: () => void
}) {
  const firstName = user.name?.trim().split(/\s+/)[0]
  return (
    <div className="dashboard">
      <header className="topbar">
        <Logo className="topbar__logo" />
        <div className="account">
          <span className="account__avatar" aria-hidden="true">
            {initials(user)}
          </span>
          <span className="account__who">
            <span className="account__name">{user.name ?? user.email}</span>
            {user.name && <span className="account__email">{user.email}</span>}
          </span>
          <button
            type="button"
            className="account__logout"
            onClick={onLogout}
            disabled={loggingOut}
          >
            {loggingOut ? 'Saindo…' : 'Sair'}
          </button>
        </div>
      </header>

      <main className="dashboard-main">
        {notice && <Alert>{notice}</Alert>}
        <h1>{firstName ? `Olá, ${firstName}!` : 'Olá!'}</h1>
        <p className="dashboard-main__lead">
          Os avisos de preço vão para <strong>{user.email}</strong>.
        </p>

        <section className="empty-state">
          <span className="empty-state__icon">
            <TagIcon />
          </span>
          <h2>Seus produtos vão aparecer aqui</h2>
          <p>Em breve você vai poder cadastrar o link de um produto para acompanhar o preço dele.</p>
          <span className="empty-state__badge">Em construção</span>
        </section>
      </main>
    </div>
  )
}

// Aviso em destaque (ex.: um login que deu errado). role="alert" faz o leitor de tela lê-lo na hora.
function Alert({ children }: { children: ReactNode }) {
  return (
    <div className="alert" role="alert">
      <AlertIcon />
      <p>{children}</p>
    </div>
  )
}

// Iniciais para o avatar: "Ana Souza" vira "AS"; sem nome, a primeira letra do e-mail.
function initials(user: User): string {
  const words = (user.name ?? '').trim().split(/\s+/).filter(Boolean)
  if (words.length === 0) return user.email.charAt(0).toUpperCase()
  const first = words[0].charAt(0)
  const last = words.length > 1 ? words[words.length - 1].charAt(0) : ''
  return (first + last).toUpperCase()
}

export default HomePage
