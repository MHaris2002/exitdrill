import { useCallback } from 'react'
import { AccessLink as Link } from '../access/AccessLink'
import { Network, Plus, ArrowRight, Activity } from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage, Empty } from '../components/ui'
import { formatDate } from '../utils'

export default function Dependencies({
  workspaceId,
}: {
  workspaceId: string
}) {
  const loader = useCallback(
    (signal: AbortSignal) => api.graphs(workspaceId, signal),
    [workspaceId],
  )
  const { data, loading, error } = useLoad(loader)

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Dependency maps</h1>
          <p>Understand how your systems, data and business processes connect.</p>
        </div>

        <Link className="button primary" to="/dependencies/new">
          <Plus size={18} /> Create map
        </Link>
      </header>

      {loading && <p>Loading dependency maps...</p>}
      {error && <ErrorMessage error={error} />}

      {data && data.length === 0 && (
        <Empty>
          No dependency maps yet. Create your first map to model
          your business operations.
        </Empty>
      )}

      <div className="resource-grid">
        {data?.map((graph) => (
          <article key={graph.id} className="panel map-card">
            <div className="map-card-icon">
              <Network size={25} />
            </div>

            <h2>{graph.name}</h2>
            <p className="graph-help">Created {formatDate(graph.created_at)}</p>

            <div className="map-card-actions">
              <Link
                className="button primary"
                to={`/dependencies/${graph.id}`}
              >
                Explore map <ArrowRight size={16} />
              </Link>

              <Link
                className="button secondary"
                to={`/drills?graph=${graph.id}`}
              >
                <Activity size={16} /> Drills
              </Link>
            </div>
          </article>
        ))}
      </div>
    </>
  )
}
