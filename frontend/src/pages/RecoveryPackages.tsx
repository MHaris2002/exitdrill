import { useCallback } from 'react'
import { useSearchParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import { Archive, ArrowLeft, ArrowRight, FileDown } from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage, Empty } from '../components/ui'
import { formatDate } from '../utils'

function PackageCatalogue({
  workspaceId,
  graphId,
}: {
  workspaceId: string
  graphId: string
}) {
  const loader = useCallback(
    (signal: AbortSignal) => api.simulations(
      workspaceId, graphId, signal,
    ),
    [workspaceId, graphId],
  )

  const { data, loading, error } = useLoad(loader)

  if (loading) return <p>Loading eligible drills...</p>
  if (error) return <ErrorMessage error={error} />

  const drills = data?.filter((simulation) =>
    simulation.engine_version.startsWith('evidence-linked'),
  ) ?? []

  return (
    <>
      {drills.length === 0 && (
        <Empty>
          No recent evidence-linked drills are available for this map.
          <Link to={`/drills/new?graph=${graphId}`}>
            {' '}Create a disruption drill.
          </Link>
        </Empty>
      )}

      <div className="resource-grid">
        {drills.map((drill) => (
          <article key={drill.id} className="panel map-card">
            <div className="map-card-icon">
              <Archive size={24} />
            </div>

            <span className="node-type-tag dataset">
              Evidence-linked drill
            </span>

            <h2>{drill.name}</h2>

            <p className="graph-help">
              Executed {formatDate(drill.created_at)}
            </p>

            <div className="map-card-actions">
              <Link
                className="button secondary"
                to={`/drills/${graphId}/${drill.id}`}
              >
                View result <ArrowRight size={16} />
              </Link>

              <Link
                className="button primary"
                to={`/drills/${graphId}/${drill.id}/package`}
              >
                <FileDown size={17} /> Configure export
              </Link>
            </div>
          </article>
        ))}
      </div>
    </>
  )
}

export default function RecoveryPackages({
  workspaceId,
}: {
  workspaceId: string
}) {
  const [params, setParams] = useSearchParams()

  const loader = useCallback(
    (signal: AbortSignal) => api.graphs(workspaceId, signal),
    [workspaceId],
  )

  const { data, error, loading } = useLoad(loader)

  const selected = data?.find(
    (graph) => graph.id === params.get('graph'),
  ) ?? data?.[0]

  return (
    <>
      <Link className="back-link" to="/drills">
        <ArrowLeft size={17} /> Disruption drills
      </Link>

      <header className="page-header">
        <div>
          <h1>Recovery packages</h1>
          <p>
            Prepare portable recovery workspaces from historical disruption evidence.
          </p>
        </div>
      </header>

      <section className="panel package-intro">
        <div className="map-card-icon">
          <Archive size={25} />
        </div>

        <div>
          <h2>Offline business recovery</h2>
          <p>
            Export selected datasets, dependency information and impact
            analysis into a ZIP archive that can be accessed locally.
          </p>
        </div>
      </section>

      {loading && <p>Loading dependency maps...</p>}
      {error && <ErrorMessage error={error} />}

      {data?.length === 0 && (
        <Empty>No dependency maps are available.</Empty>
      )}

      {selected && (
        <>
          <section className="panel">
            <label className="field-label">
              Business dependency map
              <select
                value={selected.id}
                onChange={(event) => setParams({
                  graph: event.target.value,
                })}
              >
                {data?.map((graph) => (
                  <option key={graph.id} value={graph.id}>
                    {graph.name}
                  </option>
                ))}
              </select>
            </label>

            <p className="graph-help">
              Showing eligible evidence-linked drills from the recent
              drill history. Packages are generated on demand.
            </p>
          </section>

          <PackageCatalogue
            key={selected.id}
            workspaceId={workspaceId}
            graphId={selected.id}
          />
        </>
      )}
    </>
  )
}
