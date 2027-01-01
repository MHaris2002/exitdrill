import { useCallback } from 'react'
import { useParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  GitFork,
  Network,
  ShieldCheck,
  Layers,
} from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage, Metric } from '../components/ui'
import GraphCanvas from '../components/GraphCanvas'
import { formatDate } from '../utils'

export default function GraphDetail({
  workspaceId,
}: {
  workspaceId: string
}) {
  const { graphId = '' } = useParams()

  const loader = useCallback(
    async (signal: AbortSignal) => {
      const [graph, analysis] = await Promise.all([
        api.graph(workspaceId, graphId, signal),
        api.graphAnalysis(workspaceId, graphId, signal),
      ])

      return { graph, analysis }
    },
    [workspaceId, graphId],
  )

  const { data, loading, error } = useLoad(loader)

  if (loading) return <p>Loading dependency analysis...</p>
  if (error) return <ErrorMessage error={error} />
  if (!data) return null

  const { graph, analysis } = data
  const critical = graph.nodes.filter((node) => node.critical)
  const nameOf = (id: string) =>
    graph.nodes.find((node) => node.id === id)?.label ?? id

  return (
    <>
      <Link className="back-link" to="/dependencies">
        <ArrowLeft size={17} /> Dependency maps
      </Link>

      <header className="page-header">
        <div>
          <h1>{graph.name}</h1>
          <p>Created {formatDate(graph.created_at)}</p>
        </div>

        <div className="map-card-actions">
          <Link
            className="button secondary"
            to={`/dependencies/${graph.id}/revise`}
          >
            <GitFork size={17} /> Create revision
          </Link>

          <Link
            className="button primary"
            to={`/drills?graph=${graph.id}`}
          >
            <Activity size={17} /> View drills
          </Link>
        </div>
      </header>

      <div className="metrics-grid four-metric-grid">
        <Metric
          label="Components"
          value={analysis.node_count}
          icon={<Network size={21} />}
        />
        <Metric
          label="Critical processes"
          value={critical.length}
          icon={<ShieldCheck size={21} />}
        />
        <Metric
          label="Requirement groups"
          value={analysis.requirement_group_count}
          icon={<Layers size={21} />}
        />
        <Metric
          label="Single points of failure"
          value={analysis.single_points_of_failure.length}
          icon={<AlertTriangle size={21} />}
        />
      </div>

      <section className="panel graph-panel">
        <h2>Business dependency map</h2>
        <GraphCanvas nodes={graph.nodes} requirements={graph.requirements} />
      </section>

      <section className="panel">
        <div className="section-heading">
          <h2>Single points of failure</h2>
        </div>

        {analysis.single_points_of_failure.length === 0 ? (
          <div className="analysis-clear">
            <ShieldCheck size={20} />
            No single points of failure were identified under the
            structural model assumptions.
          </div>
        ) : (
          <div className="risk-list">
            {analysis.single_points_of_failure.map((failure) => (
              <article
                key={failure.failed_node_id}
                className="risk-card"
              >
                <div className="risk-heading">
                  <AlertTriangle size={20} />
                  <strong>{nameOf(failure.failed_node_id)}</strong>
                </div>

                <p>
                  Failure could affect {failure.affected_nodes.length}
                  {' '}other modelled components.
                </p>

                <strong>Affected critical processes</strong>
                <div className="column-tags">
                  {failure.affected_critical_processes.map((id) => (
                    <span key={id}>{nameOf(id)}</span>
                  ))}
                  {!failure.affected_critical_processes.length && (
                    <span>None identified</span>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}

        <p className="limitation">{analysis.assumption}</p>
      </section>

      <div className="graph-editor-grid">
        <section className="panel">
          <h2>Root components</h2>
          <p className="graph-help">
            Components without configured prerequisites.
          </p>
          <div className="graph-item-grid">
            {analysis.root_ids.map((id) => (
              <div className="graph-item" key={id}>{nameOf(id)}</div>
            ))}
          </div>
        </section>

        <section className="panel">
          <h2>Critical processes</h2>

          {!critical.length && (
            <p className="graph-help">No critical processes configured.</p>
          )}

          <div className="graph-item-grid">
            {critical.map((node) => (
              <div className="graph-item" key={node.id}>
                <strong>{node.label}</strong>
                <span className="danger-text">Critical process</span>
              </div>
            ))}
          </div>
        </section>
      </div>
    </>
  )
}
