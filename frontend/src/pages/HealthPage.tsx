// Página de status do sistema (rota /health): mostra se a API e o banco de dados estão no ar.
import { useEffect, useState } from 'react'

// Formato da resposta de GET /api/health (o mesmo HealthResponse da API).
type Health = {
  status: 'ok' | 'error'
  database: 'ok' | 'unreachable'
}

// Resultado de uma verificação: ainda carregando, resposta da API ou API inacessível.
type Check =
  | { kind: 'loading' }
  | { kind: 'answered'; health: Health }
  | { kind: 'unreachable' }

// Uma linha da tela: o estado (define o ícone e a cor) e o texto.
type Row = {
  status: 'ok' | 'error' | 'unknown'
  text: string
}

async function fetchHealth(): Promise<Check> {
  try {
    const response = await fetch('/api/health')
    // 200 (tudo ok) e 503 (banco fora) trazem o JSON da API. Qualquer outro código
    // (ex.: 502, quando o Vite não consegue falar com a API) conta como API inacessível.
    if (response.status !== 200 && response.status !== 503) {
      return { kind: 'unreachable' }
    }
    return { kind: 'answered', health: (await response.json()) as Health }
  } catch {
    // Falha de rede: nem o servidor do Vite respondeu.
    return { kind: 'unreachable' }
  }
}

// Traduz o resultado da verificação nas duas linhas da tela.
function rowsFor(check: Exclude<Check, { kind: 'loading' }>): { api: Row; database: Row } {
  if (check.kind === 'unreachable') {
    return {
      api: { status: 'error', text: 'fora do ar' },
      database: { status: 'unknown', text: 'sem informação (a API não respondeu)' },
    }
  }
  return {
    api: { status: 'ok', text: 'no ar' },
    database:
      check.health.database === 'ok'
        ? { status: 'ok', text: 'conectado' }
        : { status: 'error', text: 'fora do ar' },
  }
}

const ICONS: Record<Row['status'], string> = { ok: '✅', error: '❌', unknown: '❔' }

function StatusRow({ label, row }: { label: string; row: Row }) {
  return (
    <li className={`status-row ${row.status}`}>
      <span className="label">{label}</span>
      <span>
        {ICONS[row.status]} {row.text}
      </span>
    </li>
  )
}

function HealthPage() {
  const [check, setCheck] = useState<Check>({ kind: 'loading' })
  // Cada clique em "Verificar de novo" muda este número, e isso refaz a verificação.
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    // "ignore" descarta a resposta de uma verificação que já foi substituída por outra.
    let ignore = false
    fetchHealth().then((result) => {
      if (!ignore) setCheck(result)
    })
    return () => {
      ignore = true
    }
  }, [attempt])

  function checkAgain() {
    setCheck({ kind: 'loading' })
    setAttempt((n) => n + 1)
  }

  const rows = check.kind === 'loading' ? null : rowsFor(check)

  return (
    <main>
      <h1>NoPreco</h1>
      <p className="subtitle">Status do sistema</p>

      {rows === null ? (
        <p>Verificando…</p>
      ) : (
        <ul className="status-list">
          <StatusRow label="API" row={rows.api} />
          <StatusRow label="Banco de dados" row={rows.database} />
        </ul>
      )}

      <button type="button" onClick={checkAgain} disabled={rows === null}>
        Verificar de novo
      </button>

      <p>
        <a href="/api/docs">Documentação da API</a>
      </p>
    </main>
  )
}

export default HealthPage
