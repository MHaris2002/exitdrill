import { useCallback, useState } from 'react'

import {
  LogIn,
  LogOut,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react'

import { api } from '../api'
import { useAuth } from '../auth/AuthContext'
import { useLoad } from '../hooks/useLoad'
import { Empty, ErrorMessage } from '../components/ui'

import {
  ActivityOutcome,
  ActivityStat,
  ActivityPagination,
  ActivityDetails,
} from '../components/ActivityControls'

import {
  formatActivityTime,
  securityActionLabel,
} from '../domain/activity'

const PAGE_SIZE = 20

export default function AccountSecurity() {
  const { user } = useAuth()

  const [query, setQuery] = useState({
    offset: 0,
  })

  const loader = useCallback(
    async (signal: AbortSignal) => {
      const page = await api.accountSecurityEvents(
        PAGE_SIZE,
        query.offset,
        signal,
      )

      if (page.items.some(
        event => event.actor_user_id !== user.id
      )) {
        throw new Error(
          'Invalid account security response.'
        )
      }

      return page
    },
    [query, user.id],
  )

  const { data, loading, error } = useLoad(loader)

  return (
    <section className="activity-page">
      <div className="activity-heading">
        <div>
          <h1>
            <ShieldCheck size={27} />
            Account security
          </h1>

          <p>
            Review authenticated activity associated
            with your personal account.
          </p>
        </div>

        <button
          className="button secondary"
          disabled={loading}
          onClick={() =>
            setQuery(current => ({ ...current }))
          }
        >
          <RefreshCw size={17} />
          Refresh history
        </button>
      </div>

      <div className="activity-panel security-profile">
        <div className="security-profile-icon">
          <ShieldCheck size={28} />
        </div>

        <div>
          <h2>{user.display_name}</h2>
          <p>{user.email}</p>
        </div>

        <span className="activity-status success">
          Authenticated
        </span>
      </div>

      {data && (
        <div className="activity-stat-grid">
          <ActivityStat
            label="Recorded security events"
            value={data.total}
          />

          <ActivityStat
            label="Logins on this page"
            value={data.items.filter(event =>
              event.action === 'auth.login' &&
              event.outcome === 'success'
            ).length}
          />

          <ActivityStat
            label="Logouts on this page"
            value={data.items.filter(event =>
              event.action === 'auth.logout' &&
              event.outcome === 'success'
            ).length}
          />
        </div>
      )}

      <div className="activity-panel">
        <div className="activity-panel-heading">
          <h2>Authentication history</h2>
          <span>All timestamps in UTC</span>
        </div>

        {loading && (
          <Empty>Loading security history...</Empty>
        )}

        {error && <ErrorMessage error={error} />}

        {data && data.items.length === 0 && (
          <Empty>
            No authenticated security events have been recorded.
          </Empty>
        )}

        {data && data.items.length > 0 && (
          <div className="security-event-list">
            {data.items.map(event => {
              const Icon = event.action === 'auth.logout'
                ? LogOut
                : event.action === 'auth.login'
                  ? LogIn
                  : ShieldCheck

              return (
                <article
                  className="security-event"
                  key={event.id}
                >
                  <div className="security-event-icon">
                    <Icon size={21} />
                  </div>

                  <div className="security-event-main">
                    <strong>
                      {securityActionLabel(event.action)}
                    </strong>

                    <time dateTime={event.occurred_at}>
                      {formatActivityTime(event.occurred_at)}
                    </time>
                  </div>

                  <ActivityOutcome
                    outcome={event.outcome}
                  />

                  <ActivityDetails fields={[
                    ['Event ID', event.id],
                    ['Action', event.action],
                    ['HTTP status', event.status_code],
                  ]} />
                </article>
              )
            })}
          </div>
        )}

        {data && (
          <ActivityPagination
            total={data.total}
            offset={data.offset}
            limit={data.limit}
            count={data.items.length}
            onChange={offset => setQuery({ offset })}
          />
        )}
      </div>

      <p className="activity-note">
        This history contains events attributed to your
        authenticated account. Anonymous authentication
        attempts are not included.
      </p>
    </section>
  )
}
