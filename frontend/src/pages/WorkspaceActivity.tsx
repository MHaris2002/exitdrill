import { useCallback, useState } from 'react'
import { ClipboardList, RefreshCw } from 'lucide-react'

import {
  api,
  type AuditQuery,
} from '../api'

import {
  workspaceActionLabels,
  workspaceActionLabel,
  formatActivityTime,
} from '../domain/activity'

import {
  ActivityOutcome,
  ActivityStat,
  ActivityPagination,
  ActivityDetails,
} from '../components/ActivityControls'

import { Empty, ErrorMessage } from '../components/ui'
import { useLoad } from '../hooks/useLoad'

const PAGE_SIZE = 20

export default function WorkspaceActivity({
  workspaceId,
}: {
  workspaceId: string
}) {
  const [query, setQuery] = useState<AuditQuery>({
    limit: PAGE_SIZE,
    offset: 0,
    action: '',
    outcome: '',
  })

  const loader = useCallback(
    async (signal: AbortSignal) => {
      const page = await api.workspaceAuditEvents(
        workspaceId,
        query,
        signal,
      )

      if (page.items.some(
        event => event.workspace_id !== workspaceId
      )) {
        throw new Error(
          'Invalid workspace activity response.'
        )
      }

      return page
    },
    [workspaceId, query],
  )

  const { data, loading, error } = useLoad(loader)

  return (
    <section className="activity-page">
      <div className="activity-heading">
        <div>
          <h1>
            <ClipboardList size={27} />
            Workspace activity
          </h1>

          <p>
            Review recorded operations and access decisions
            for this workspace.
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
          Refresh activity
        </button>
      </div>

      {data && (
        <div className="activity-stat-grid">
          <ActivityStat
            label="Matching audit events"
            value={data.total}
          />

          <ActivityStat
            label="Successful on this page"
            value={data.items.filter(
              event => event.outcome === 'success'
            ).length}
          />

          <ActivityStat
            label="Denied or failed on this page"
            value={data.items.filter(
              event => event.outcome !== 'success'
            ).length}
          />
        </div>
      )}

      <div className="activity-panel">
        <div className="activity-panel-heading">
          <h2>Audit history</h2>

          <span>All timestamps in UTC</span>
        </div>

        <div className="activity-toolbar">
          <label>
            Action
            <select
              value={query.action}
              onChange={event =>
                setQuery(current => ({
                  ...current,
                  action: event.target.value,
                  offset: 0,
                }))
              }
            >
              <option value="">All actions</option>

              {Object.entries(
                workspaceActionLabels
              ).map(([value, label]) => (
                <option value={value} key={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>

          <label>
            Outcome
            <select
              value={query.outcome}
              onChange={event =>
                setQuery(current => ({
                  ...current,
                  outcome: event.target.value as AuditQuery['outcome'],
                  offset: 0,
                }))
              }
            >
              <option value="">All outcomes</option>
              <option value="success">Success</option>
              <option value="denied">Denied</option>
              <option value="failed">Failed</option>
            </select>
          </label>

          <button
            className="button secondary"
            onClick={() =>
              setQuery({
                limit: PAGE_SIZE,
                offset: 0,
                action: '',
                outcome: '',
              })
            }
          >
            Clear filters
          </button>
        </div>

        {loading && (
          <Empty>Loading workspace activity...</Empty>
        )}

        {error && <ErrorMessage error={error} />}

        {data && data.items.length === 0 && (
          <Empty>
            No audit events match the selected filters.
          </Empty>
        )}

        {data && data.items.length > 0 && (
          <div className="activity-table-scroll">
            <table
              className="activity-table"
              aria-label="Workspace audit history"
            >
              <thead>
                <tr>
                  <th>Activity</th>
                  <th>Performed by</th>
                  <th>Role</th>
                  <th>Outcome</th>
                  <th>Occurred at</th>
                  <th>Event details</th>
                </tr>
              </thead>

              <tbody>
                {data.items.map(event => (
                  <tr key={event.id}>
                    <td>
                      <strong>
                        {workspaceActionLabel(event.action)}
                      </strong>

                      <small>
                        {event.resource_type.replace(/_/g, ' ')}
                      </small>
                    </td>

                    <td>
                      {event.actor_name ?? 'Account unavailable'}
                    </td>

                    <td>
                      <span className="activity-role">
                        {event.actor_role}
                      </span>
                    </td>

                    <td>
                      <ActivityOutcome
                        outcome={event.outcome}
                      />
                    </td>

                    <td>
                      <time dateTime={event.occurred_at}>
                        {formatActivityTime(event.occurred_at)}
                      </time>
                    </td>

                    <td>
                      <ActivityDetails fields={[
                        ['Event ID', event.id],
                        ['Actor ID', event.actor_user_id],
                        ['Action', event.action],
                        ['Resource', event.resource_type],
                        ['Target ID', event.target_id],
                        ['HTTP status', event.status_code],
                      ]} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {data && (
          <ActivityPagination
            total={data.total}
            offset={data.offset}
            limit={data.limit}
            count={data.items.length}
            onChange={offset =>
              setQuery(current => ({
                ...current,
                offset,
              }))
            }
          />
        )}
      </div>

      <p className="activity-note">
        Recorded activity reflects historical API events.
        A successful event does not establish operational
        recovery or production readiness.
      </p>
    </section>
  )
}
