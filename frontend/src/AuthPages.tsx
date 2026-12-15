import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import './Landing.css'
import './Auth.css'
import { AuthError, ROLES, fetchMe, login, safeNext, signup } from './auth'

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/

function passwordRules(pw: string) {
  return [
    { ok: pw.length >= 10, label: 'At least 10 characters' },
    { ok: /[a-z]/.test(pw) && /[A-Z]/.test(pw), label: 'Upper and lower case letters' },
    { ok: /[\d\W_]/.test(pw), label: 'A number or symbol' },
  ]
}

function nextFromUrl() {
  return safeNext(new URLSearchParams(window.location.search).get('next'))
}

/** If a valid session already exists, skip the form. */
function useRedirectIfSignedIn() {
  useEffect(() => {
    fetchMe()
      .then((u) => {
        if (u) window.location.replace(nextFromUrl())
      })
      .catch(() => undefined)
  }, [])
}

/* ---------- shared pieces ---------- */

function Layout({ children, panel }: { children: ReactNode; panel: ReactNode }) {
  return (
    <div className="au">
      <div className="au-main">
        <a href="/" className="lp-wordmark" aria-label="Neuro AI home">
          Neuro <span className="mark">AI</span>
        </a>
        <main id="main" className="au-form-wrap">
          {children}
        </main>
        <p className="au-foot">Neuro produces AI-generated drafts for clinician review. It is not a diagnostic device.</p>
      </div>
      <aside className="au-panel" aria-label="About Neuro">
        {panel}
      </aside>
    </div>
  )
}

function Field({
  label,
  error,
  hint,
  aside,
  children,
  id,
}: {
  label: string
  error?: string | null
  hint?: ReactNode
  aside?: ReactNode
  children: ReactNode
  id: string
}) {
  return (
    <div className="au-field">
      <div className="au-label-row">
        <label className="au-label" htmlFor={id}>
          {label}
        </label>
        {aside}
      </div>
      {children}
      {error ? (
        <p className="au-error" id={`${id}-err`} role="alert">
          {error}
        </p>
      ) : hint ? (
        <p className="au-hint" id={`${id}-hint`}>
          {hint}
        </p>
      ) : null}
    </div>
  )
}

function PasswordInput({
  id,
  value,
  onChange,
  onBlur,
  invalid,
  disabled,
  autoComplete,
}: {
  id: string
  value: string
  onChange: (v: string) => void
  onBlur?: () => void
  invalid: boolean
  disabled: boolean
  autoComplete: string
}) {
  const [show, setShow] = useState(false)
  return (
    <div className="au-pw">
      <input
        id={id}
        className="au-input"
        type={show ? 'text' : 'password'}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onBlur={onBlur}
        autoComplete={autoComplete}
        aria-invalid={invalid || undefined}
        aria-describedby={invalid ? `${id}-err` : undefined}
        disabled={disabled}
      />
      <button type="button" className="au-reveal" onClick={() => setShow((s) => !s)} aria-label={show ? 'Hide password' : 'Show password'} disabled={disabled}>
        {show ? 'Hide' : 'Show'}
      </button>
    </div>
  )
}

function SubmitButton({ busy, children, busyText }: { busy: boolean; children: ReactNode; busyText: string }) {
  return (
    <button type="submit" className="lp-btn primary lg" disabled={busy} aria-busy={busy || undefined}>
      {busy ? (
        <>
          <span className="au-spin" aria-hidden="true" /> {busyText}
        </>
      ) : (
        children
      )}
    </button>
  )
}

function ScanPanel() {
  return (
    <>
      <p className="lp-kicker">Neuro workspace</p>
      <div>
        <blockquote>“A consistent first outline, so the time goes into the judgement.”</blockquote>
        <figure>
          <div className="au-shot">
            <img src="/demos/tumor-b/scan.png" alt="" />
            <img src="/demos/tumor-b/label.png" alt="" className="mask" />
          </div>
          <figcaption>BraTS 2020 reference slice, shown for illustration.</figcaption>
        </figure>
      </div>
      <p className="note">Brain MRI · Heart MRI · Kidney CT · Liver CT · Lung CT</p>
    </>
  )
}

/* ---------- Sign in ---------- */

export function LoginPage() {
  useRedirectIfSignedIn()
  const params = new URLSearchParams(window.location.search)
  const [email, setEmail] = useState(params.get('email') ?? '')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(true)
  const [touched, setTouched] = useState({ email: false, password: false })
  const [status, setStatus] = useState<'idle' | 'busy' | 'done'>('idle')
  const [error, setError] = useState<string | null>(null)
  const alertRef = useRef<HTMLDivElement>(null)

  const emailErr = !email.trim() ? 'Enter your work email.' : !EMAIL_RE.test(email.trim()) ? 'Enter a valid email, like name@hospital.org.' : null
  const pwErr = !password ? 'Enter your password.' : null

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setTouched({ email: true, password: true })
    if (emailErr || pwErr) return
    setStatus('busy')
    setError(null)
    try {
      await login(email.trim(), password, remember)
      setStatus('done')
      window.location.assign(nextFromUrl())
    } catch (err) {
      setStatus('idle')
      setError(err instanceof AuthError ? err.message : 'Sign-in failed. Please try again.')
      requestAnimationFrame(() => alertRef.current?.focus())
    }
  }

  const busy = status !== 'idle'

  return (
    <Layout panel={<ScanPanel />}>
      <h1 className="au-title">Sign in to Neuro</h1>
      <p className="au-sub">Pick up your review queue where you left off.</p>

      {params.get('expired') && !error && status === 'idle' && (
        <div className="au-alert info" role="status">
          <p>Your session ended. Sign in again to keep working.</p>
        </div>
      )}
      {params.get('created') && !error && status === 'idle' && (
        <div className="au-alert ok" role="status">
          <p>Account ready. Sign in to continue.</p>
        </div>
      )}
      {error && (
        <div className="au-alert bad" role="alert" tabIndex={-1} ref={alertRef}>
          <p>{error}</p>
        </div>
      )}
      {status === 'done' && (
        <div className="au-alert ok" role="status">
          <p>Signed in. Opening your workspace…</p>
        </div>
      )}

      <form className="au-form" onSubmit={submit} noValidate>
        <Field id="li-email" label="Work email" error={touched.email ? emailErr : null}>
          <input
            id="li-email"
            className="au-input"
            type="email"
            autoComplete="email"
            placeholder="name@hospital.org"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value)
              setError(null)
            }}
            onBlur={() => setTouched((t) => ({ ...t, email: true }))}
            aria-invalid={(touched.email && !!emailErr) || undefined}
            aria-describedby={touched.email && emailErr ? 'li-email-err' : undefined}
            disabled={busy}
          />
        </Field>
        <Field
          id="li-pw"
          label="Password"
          error={touched.password ? pwErr : null}
          aside={
            <button type="button" className="au-link" onClick={() => setError('Password resets are handled by your workspace admin. Ask them to reset your account.')}>
              Forgot password?
            </button>
          }
        >
          <PasswordInput
            id="li-pw"
            value={password}
            onChange={(v) => {
              setPassword(v)
              setError(null)
            }}
            onBlur={() => setTouched((t) => ({ ...t, password: true }))}
            invalid={touched.password && !!pwErr}
            disabled={busy}
            autoComplete="current-password"
          />
        </Field>
        <label className="au-check">
          <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} disabled={busy} />
          Keep me signed in on this device for 30 days
        </label>
        <SubmitButton busy={busy} busyText="Signing in…">
          Sign in
        </SubmitButton>
      </form>

      <p className="au-switch">
        New to Neuro? <a href={`/signup${window.location.search}`}>Create an account</a>
      </p>
    </Layout>
  )
}

/* ---------- Sign up ---------- */

export function SignupPage() {
  useRedirectIfSignedIn()
  const [step, setStep] = useState<1 | 2>(1)
  const [form, setForm] = useState({ name: '', email: '', organization: '', role: '', password: '', terms: false })
  const [touched, setTouched] = useState<Record<string, boolean>>({})
  const [serverFields, setServerFields] = useState<Record<string, string>>({})
  const [status, setStatus] = useState<'idle' | 'busy' | 'done'>('idle')
  const [error, setError] = useState<string | null>(null)
  const headingRef = useRef<HTMLHeadingElement>(null)
  const alertRef = useRef<HTMLDivElement>(null)

  const set = <K extends keyof typeof form>(k: K, v: (typeof form)[K]) => {
    setForm((f) => ({ ...f, [k]: v }))
    setServerFields((s) => {
      const { [k]: _drop, ...rest } = s
      return rest
    })
    setError(null)
  }
  const blur = (k: string) => () => setTouched((t) => ({ ...t, [k]: true }))

  const rules = passwordRules(form.password)
  const errs = {
    name: form.name.trim().length < 2 ? 'Enter your full name.' : null,
    email: !form.email.trim() ? 'Enter your work email.' : !EMAIL_RE.test(form.email.trim()) ? 'Enter a valid email, like name@hospital.org.' : null,
    organization: form.organization.trim().length < 2 ? 'Enter your hospital, lab or organization.' : null,
    role: !form.role ? 'Choose the role closest to yours.' : null,
    password: rules.every((r) => r.ok) ? null : 'Choose a password that meets all three rules.',
    terms: form.terms ? null : 'Please accept the terms to create an account.',
  }
  const show = (k: keyof typeof errs) => serverFields[k] ?? (touched[k] ? errs[k] : null)
  const busy = status !== 'idle'

  const next = (e: FormEvent) => {
    e.preventDefault()
    setTouched((t) => ({ ...t, name: true, email: true, organization: true, role: true }))
    if (errs.name || errs.email || errs.organization || errs.role) return
    setStep(2)
    requestAnimationFrame(() => headingRef.current?.focus())
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setTouched((t) => ({ ...t, password: true, terms: true }))
    if (errs.password || errs.terms) return
    setStatus('busy')
    setError(null)
    try {
      await signup({
        name: form.name.trim(),
        email: form.email.trim(),
        organization: form.organization.trim(),
        role: form.role,
        password: form.password,
        accept_terms: form.terms,
      })
      setStatus('done')
      setTimeout(() => window.location.assign(nextFromUrl()), 700)
    } catch (err) {
      setStatus('idle')
      if (err instanceof AuthError) {
        setServerFields(err.fields)
        setError(err.message)
        // Field errors from step 1 (e.g. email already registered) → go back so they're visible.
        if (err.status === 409 || ['name', 'email', 'organization', 'role'].some((f) => err.fields[f])) setStep(1)
      } else {
        setError('Sign-up failed. Please try again.')
      }
      requestAnimationFrame(() => alertRef.current?.focus())
    }
  }

  return (
    <Layout
      panel={
        <>
          <p className="lp-kicker">Workspace account</p>
          <div>
            <blockquote>A shared place to review AI drafts, with a record of every decision.</blockquote>
            <ul>
              <li>Brain and heart MRI plus kidney, liver and lung CT in one flow</li>
              <li>Your reviews and summaries are tied to your account</li>
              <li>Passwords are hashed; sessions can be signed out anytime</li>
            </ul>
          </div>
          <p className="note">Outputs are review drafts. A qualified clinician makes every decision.</p>
        </>
      }
    >
      <div className="au-progress">
        <span>Step {step} of 2</span>
        <span className="au-progress-bar" aria-hidden="true">
          <span className="on" />
          <span className={step === 2 ? 'on' : ''} />
        </span>
      </div>
      <h1 className="au-title" ref={headingRef} tabIndex={-1} style={{ outline: 'none' }}>
        {step === 1 ? 'Create your account' : 'Secure your account'}
      </h1>
      <p className="au-sub">{step === 1 ? 'It takes about a minute.' : `Signing up as ${form.email.trim()}.`}</p>

      {error && (
        <div className="au-alert bad" role="alert" tabIndex={-1} ref={alertRef}>
          <p>
            {error}
            {error.includes('already exists') && (
              <>
                {' '}
                <a href={`/login?email=${encodeURIComponent(form.email.trim())}`}>Go to sign in</a>
              </>
            )}
          </p>
        </div>
      )}
      {status === 'done' && (
        <div className="au-alert ok" role="status">
          <p>Account created. Opening your workspace…</p>
        </div>
      )}

      {step === 1 ? (
        <form className="au-form" onSubmit={next} noValidate>
          <Field id="su-name" label="Full name" error={show('name')}>
            <input id="su-name" className="au-input" autoComplete="name" value={form.name} onChange={(e) => set('name', e.target.value)} onBlur={blur('name')} aria-invalid={!!show('name') || undefined} aria-describedby={show('name') ? 'su-name-err' : undefined} />
          </Field>
          <Field id="su-email" label="Work email" error={show('email')}>
            <input id="su-email" className="au-input" type="email" autoComplete="email" placeholder="name@hospital.org" value={form.email} onChange={(e) => set('email', e.target.value)} onBlur={blur('email')} aria-invalid={!!show('email') || undefined} aria-describedby={show('email') ? 'su-email-err' : undefined} />
          </Field>
          <Field id="su-org" label="Organization" error={show('organization')}>
            <input id="su-org" className="au-input" autoComplete="organization" value={form.organization} onChange={(e) => set('organization', e.target.value)} onBlur={blur('organization')} aria-invalid={!!show('organization') || undefined} aria-describedby={show('organization') ? 'su-org-err' : undefined} />
          </Field>
          <Field id="su-role" label="Role" error={show('role')}>
            <select id="su-role" className="au-input" value={form.role} onChange={(e) => set('role', e.target.value)} onBlur={blur('role')} aria-invalid={!!show('role') || undefined} aria-describedby={show('role') ? 'su-role-err' : undefined}>
              <option value="" disabled>
                Select your role
              </option>
              {ROLES.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </Field>
          <button type="submit" className="lp-btn primary lg">
            Continue
          </button>
        </form>
      ) : (
        <form className="au-form" onSubmit={submit} noValidate>
          <Field id="su-pw" label="Password" error={show('password')}>
            <PasswordInput id="su-pw" value={form.password} onChange={(v) => set('password', v)} onBlur={blur('password')} invalid={!!show('password')} disabled={busy} autoComplete="new-password" />
          </Field>
          <ul className="au-rules" aria-label="Password rules">
            {rules.map((r) => (
              <li key={r.label} className={r.ok ? 'ok' : ''}>
                {r.label}
                <span className="sr-only">{r.ok ? ' (met)' : ' (not met)'}</span>
              </li>
            ))}
          </ul>
          <div>
            <label className="au-check">
              <input
                type="checkbox"
                checked={form.terms}
                onChange={(e) => {
                  set('terms', e.target.checked)
                  setTouched((t) => ({ ...t, terms: true }))
                }}
                disabled={busy}
                aria-invalid={!!show('terms') || undefined}
              />
              <span>I agree to the terms of use and understand that Neuro outputs are AI drafts that need clinical review.</span>
            </label>
            {show('terms') && (
              <p className="au-error" role="alert" style={{ marginTop: '0.35rem', paddingLeft: '1.6rem' }}>
                {show('terms')}
              </p>
            )}
          </div>
          <div className="au-row">
            <button type="button" className="lp-btn ghost lg" onClick={() => setStep(1)} disabled={busy} style={{ flex: '0 0 auto' }}>
              Back
            </button>
            <SubmitButton busy={busy} busyText="Creating account…">
              Create account
            </SubmitButton>
          </div>
        </form>
      )}

      <div className="au-divider">
        <p className="lp-label">What you can review</p>
        <ul className="au-organs">
          {[
            ['Brain', 'MRI'],
            ['Kidney', 'CT'],
            ['Liver', 'CT'],
            ['Lung', 'CT'],
            ['Heart', 'MRI'],
          ].map(([o, m]) => (
            <li key={o}>
              {o}
              <span>{m}</span>
            </li>
          ))}
        </ul>
      </div>

      <p className="au-switch">
        Already have an account? <a href={`/login${window.location.search}`}>Sign in</a>
      </p>
    </Layout>
  )
}
