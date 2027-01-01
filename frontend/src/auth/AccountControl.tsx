import { useState } from 'react'
import { Link } from 'react-router'
import { LogOut, UserRound } from 'lucide-react'
import { useAuth } from './AuthContext'

export default function AccountControl() {
  const { user, logout } = useAuth()

  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')

  async function signOut() {
    if (pending) return

    setPending(true)
    setError('')

    try {
      await logout()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to sign out. Please try again.'
      )

      setPending(false)
    }
  }

  return (
    <div className="auth-account-control">
      <div className="auth-account-main">
        <div className="auth-account-avatar">
          <UserRound size={19} />
        </div>

        <div className="auth-account-details">
          <strong>{user.display_name}</strong>
          <span>{user.email}</span>

          <Link
            className="account-security-link"
            to="/account/security"
          >
            Account security
          </Link>
        </div>

        <button
          type="button"
          className="button secondary auth-logout-button"
          onClick={signOut}
          disabled={pending}
          aria-label="Sign out"
        >
          <LogOut size={17} />

          {pending ? 'Signing out...' : 'Sign out'}
        </button>
      </div>

      {error && (
        <p className="auth-account-error" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}
