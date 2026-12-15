import { useEffect, useState } from 'react'
import './Landing.css'
import './Auth.css'
import App from './App.tsx'
import { AuthError, fetchMe, logout, type User } from './auth'

function initials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? '')
    .join('')
}

/** Requires a signed-in user, then renders the existing workspace (App) unchanged. */
export default function WorkspaceGate() {
  const [state, setState] = useState<{ kind: 'checking' } | { kind: 'ready'; user: User } | { kind: 'offline'; message: string }>({ kind: 'checking' })
  const [signingOut, setSigningOut] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let cancelled = false
    fetchMe()
      .then((user) => {
        if (cancelled) return
        if (user) setState({ kind: 'ready', user })
        else window.location.replace(`/login?next=${encodeURIComponent(window.location.pathname)}`)
      })
      .catch((err) => {
        if (!cancelled) setState({ kind: 'offline', message: err instanceof AuthError ? err.message : 'Can’t reach the Neuro API.' })
      })
    return () => {
      cancelled = true
    }
  }, [attempt])

  if (state.kind === 'checking') {
    return (
      <div className="au-loading" role="status">
        <span className="au-spin" aria-hidden="true" />
        Checking your session…
      </div>
    )
  }

  if (state.kind === 'offline') {
    return (
      <div className="au-loading" role="alert">
        <p style={{ margin: 0, fontWeight: 600, color: 'var(--ink)' }}>We couldn’t confirm your sign-in.</p>
        <p style={{ margin: 0, maxWidth: '28rem', textAlign: 'center' }}>{state.message} Sign-in needs the Neuro API to be running.</p>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <button type="button" className="lp-btn primary" onClick={() => { setState({ kind: 'checking' }); setAttempt((a) => a + 1) }}>
            Try again
          </button>
          <a href="/" className="lp-btn ghost">
            Back to home
          </a>
        </div>
      </div>
    )
  }

  const { user } = state
  return (
    <>
      <header className="au-bar">
        <div className="au-bar-inner">
          <a href="/" className="lp-wordmark" aria-label="Neuro AI home">
            Neuro <span className="mark">AI</span>
          </a>
          <div className="au-user">
            <span className="au-avatar" aria-hidden="true">
              {initials(user.name)}
            </span>
            <span className="au-who">
              <strong>{user.name}</strong>
              <span>
                {user.role}
                {user.organization ? ` · ${user.organization}` : ''}
              </span>
            </span>
            <a href="/" className="lp-btn ghost au-about">
              About Neuro AI
            </a>
            <button
              type="button"
              className="lp-btn ghost"
              disabled={signingOut}
              onClick={async () => {
                setSigningOut(true)
                await logout()
                window.location.assign('/login')
              }}
            >
              {signingOut ? 'Signing out…' : 'Sign out'}
            </button>
          </div>
        </div>
      </header>
      <App />
    </>
  )
}
