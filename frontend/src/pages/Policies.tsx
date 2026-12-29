import { useCallback } from 'react'
import { AccessLink as Link } from '../access/AccessLink'
import { ShieldCheck, Plus, ArrowRight, Play } from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage, Empty } from '../components/ui'
import { formatDate } from '../utils'

export default function Policies({
  workspaceId,
}: {
  workspaceId: string
}) {
  const loader = useCallback(
    (signal: AbortSignal) => api.policies(workspaceId, signal),
    [workspaceId],
  )

  const { data, loading, error } = useLoad(loader)

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Recovery policies</h1>
          <p>Define and verify the data requirements for business recovery.</p>
        </div>

        <Link to="/policies/new" className="button primary">
          <Plus size={18} /> Create policy
        </Link>
      </header>

      {loading && <p>Loading recovery policies...</p>}
      {error && <ErrorMessage error={error} />}

      {data?.length === 0 && (
        <Empty>
          Create your first recovery policy to validate backup datasets.
        </Empty>
      )}

      <div className="resource-grid">
        {data?.map((policy) => (
          <article key={policy.id} className="panel map-card">
            <div className="map-card-icon">
              <ShieldCheck size={24} />
            </div>

            <h2>{policy.name}</h2>

            <p className="graph-help">
              Created {formatDate(policy.created_at)}
            </p>

            <div className="map-card-actions">
              <Link
                className="button secondary"
                to={`/policies/${policy.id}`}
              >
                View policy <ArrowRight size={16} />
              </Link>

              <Link
                className="button primary"
                to={`/policies/${policy.id}/runs/new`}
              >
                <Play size={16} /> Verify data
              </Link>
            </div>
          </article>
        ))}
      </div>
    </>
  )
}
