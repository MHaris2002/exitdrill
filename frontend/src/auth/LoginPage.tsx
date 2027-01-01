import { useState, type FormEvent } from 'react'
import {
  Activity,
  ArrowRight,
  Database,
  Eye,
  EyeOff,
  LockKeyhole,
  ShieldCheck,
  Workflow,
} from 'lucide-react'

interface Props {
  onLogin: (
    email: string,
    password: string,
  ) => Promise<void>
}

export default function LoginPage({
  onLogin,
}: Props) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [visible, setVisible] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (loading) return

    setError('')
    setLoading(true)

    try {
      await onLogin(email.trim(), password)
      setPassword('')
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to sign in. Please try again.'
      )
    } finally {
      setLoading(false)
      setPassword('')
    }
  }

  return (
    <main className="auth-layout">
      <section className="auth-brand-panel">
        <div className="auth-brand">
          <span className="auth-brand-icon">
            <ShieldCheck size={30} />
          </span>

          <span>ExitDrill</span>
        </div>

        <div className="auth-brand-content">
          <h1>
            Keep your business
            <span> moving.</span>
          </h1>

          <p>
            Understand your operational dependencies,
            evaluate disruption scenarios and investigate
            recovery weaknesses before they affect
            business continuity.
          </p>

          <div className="auth-feature-list">
            <div className="auth-feature">
              <Workflow size={23} />
              <div>
                <strong>Dependency intelligence</strong>
                <span>
                  Identify critical business dependencies.
                </span>
              </div>
            </div>

            <div className="auth-feature">
              <Activity size={23} />
              <div>
                <strong>Disruption simulation</strong>
                <span>
                  Assess potential operational interruptions.
                </span>
              </div>
            </div>

            <div className="auth-feature">
              <Database size={23} />
              <div>
                <strong>Recovery verification</strong>
                <span>
                  Evaluate recovery data and recorded evidence.
                </span>
              </div>
            </div>
          </div>
        </div>

        <footer className="auth-brand-footer">
          Operational resilience platform
        </footer>
      </section>

      <section className="auth-form-panel">
        <div className="auth-form-container">
          <div className="auth-mobile-brand">
            <ShieldCheck size={27} />
            <strong>ExitDrill</strong>
          </div>

          <div className="auth-form-icon">
            <LockKeyhole size={26} />
          </div>

          <h2>Welcome back</h2>

          <p className="auth-description">
            Sign in to your ExitDrill account.
          </p>

          <form onSubmit={submit} className="auth-form">
            <label htmlFor="auth-email">
              Email address
            </label>

            <input
              id="auth-email"
              type="email"
              autoComplete="username"
              placeholder="name@company.co.uk"
              value={email}
              onChange={event =>
                setEmail(event.target.value)
              }
              required
              maxLength={254}
              disabled={loading}
            />

            <label htmlFor="auth-password">
              Password
            </label>

            <div className="auth-password-field">
              <input
                id="auth-password"
                type={visible ? 'text' : 'password'}
                autoComplete="current-password"
                placeholder="Enter your password"
                value={password}
                onChange={event =>
                  setPassword(event.target.value)
                }
                required
                maxLength={128}
                disabled={loading}
              />

              <button
                type="button"
                className="auth-password-toggle"
                aria-label={
                  visible
                    ? 'Hide password'
                    : 'Show password'
                }
                aria-pressed={visible}
                onClick={() =>
                  setVisible(current => !current)
                }
              >
                {visible
                  ? <EyeOff size={19} />
                  : <Eye size={19} />}
              </button>
            </div>

            {error && (
              <div className="auth-error" role="alert">
                {error}
              </div>
            )}

            <button
              className="auth-submit"
              type="submit"
              disabled={loading}
            >
              {loading
                ? 'Signing in...'
                : 'Sign in'}

              {!loading && <ArrowRight size={19} />}
            </button>
          </form>

          <p className="auth-account-help">
            Need an account? Contact your workspace
            administrator.
          </p>
        </div>

        <footer className="auth-form-footer">
          © {new Date().getFullYear()} ExitDrill
        </footer>
      </section>
    </main>
  )
}
