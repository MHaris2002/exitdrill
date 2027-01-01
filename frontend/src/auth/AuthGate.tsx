import {
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { Navigate, useLocation } from 'react-router'
import { ShieldCheck } from 'lucide-react'
import { authApi, type AuthUser } from './authApi'
import { AuthContext } from './AuthContext'
import LoginPage from './LoginPage'

type AuthState =
  | { status: 'loading' }
  | { status: 'anonymous' }
  | { status: 'authenticated'; user: AuthUser }
  | { status: 'error'; message: string }

export default function AuthGate({
  children,
}: {
  children: ReactNode
}) {
  const location = useLocation()

  const [state, setState] = useState<AuthState>({
    status: 'loading',
  })

  const [attempt, setAttempt] = useState(0)

  const logoutPending = useRef(false)

  useEffect(() => {
    const controller = new AbortController()

    authApi.me(controller.signal)
      .then(user => {
        if (controller.signal.aborted) return

        setState(
          user
            ? { status: 'authenticated', user }
            : { status: 'anonymous' },
        )
      })
      .catch(error => {
        if (controller.signal.aborted) return

        setState({
          status: 'error',
          message: error instanceof Error
            ? error.message
            : 'Unable to check your session.',
        })
      })

    return () => controller.abort()
  }, [attempt])

  const authenticated =
    state.status === 'authenticated'

  useEffect(() => {
    if (!authenticated) return

    let controller: AbortController | undefined

    function checkSession() {
      if (logoutPending.current) return

      controller?.abort()

      const request = new AbortController()
      controller = request

      authApi.me(request.signal)
        .then(user => {
          if (
            !request.signal.aborted &&
            !logoutPending.current &&
            user === null
          ) {
            setState(current =>
              current.status === 'authenticated'
                ? { status: 'anonymous' }
                : current
            )
          }
        })
        .catch(() => {
          // A network failure alone does not prove
          // that the session has expired.
        })
    }

    const interval = window.setInterval(
      checkSession,
      60_000,
    )

    window.addEventListener(
      'focus',
      checkSession,
    )

    return () => {
      controller?.abort()

      window.clearInterval(interval)

      window.removeEventListener(
        'focus',
        checkSession,
      )
    }
  }, [authenticated])

  async function login(
    email: string,
    password: string,
  ) {
    const user = await authApi.login(email, password)

    setState({
      status: 'authenticated',
      user,
    })
  }

  async function logout() {
    if (logoutPending.current) return

    logoutPending.current = true

    try {
      await authApi.logout()

      setState({
        status: 'anonymous',
      })
    } finally {
      logoutPending.current = false
    }
  }

  if (state.status === 'loading') {
    return (
      <main className="auth-screen">
        <ShieldCheck size={42} />

        <h2>ExitDrill</h2>

        <p>Checking your session...</p>
      </main>
    )
  }

  if (state.status === 'error') {
    return (
      <main className="auth-screen">
        <ShieldCheck size={42} />

        <h2>Unable to connect</h2>

        <p role="alert">{state.message}</p>

        <button
          className="auth-retry"
          onClick={() => {
            setState({ status: 'loading' })
            setAttempt(current => current + 1)
          }}
        >
          Try again
        </button>
      </main>
    )
  }

  if (state.status === 'anonymous') {
    if (location.pathname !== '/login') {
      return <Navigate to="/login" replace />
    }

    return <LoginPage onLogin={login} />
  }

  if (location.pathname === '/login') {
    return <Navigate to="/" replace />
  }

  return (
    <AuthContext.Provider
      value={{
        user: state.user,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}
