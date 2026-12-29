import { useCallback, useState } from 'react'
import { useParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import {
  ArrowLeft,
  Archive,
  Database,
  Download,
  FileJson,
  FileText,
  ShieldCheck,
} from 'lucide-react'
import { api } from '../api'
import type {
  Dataset,
  EvidenceSimulation,
  GraphDetail,
  GraphNodeSpec,
} from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage, Empty, Status } from '../components/ui'
import { formatDate, message } from '../utils'

function ExportForm({
  workspaceId,
  graph,
  evidence,
  datasets,
}: {
  workspaceId: string
  graph: GraphDetail
  evidence: EvidenceSimulation
  datasets: Dataset[]
}) {
  const simulation = evidence.simulation

  const [selected, setSelected] = useState<string[]>([])
  const [confirmed, setConfirmed] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const linked = new Map<string, GraphNodeSpec[]>()

  for (const node of graph.nodes) {
    if (node.kind !== 'dataset' || !node.dataset_id) continue

    const id = node.dataset_id
    linked.set(id, [...(linked.get(id) ?? []), node])
  }

  const options = Array.from(linked.entries()).map(([id, nodes]) => ({
    id,
    nodes,
    dataset: datasets.find((dataset) => dataset.id === id),
  }))

  const selectedOptions = options.filter(
    (option) => selected.includes(option.id),
  )

  const recordCount = selectedOptions.every(
    (option) => Boolean(option.dataset),
  )
    ? selectedOptions.reduce(
        (total, option) => total + (option.dataset?.row_count ?? 0),
        0,
      )
    : null

  function toggleDataset(id: string, checked: boolean) {
    setError('')
    setNotice('')

    if (checked && selected.length >= 5) {
      setError('A recovery package can include at most five datasets.')
      return
    }

    setConfirmed(false)

    setSelected((current) => checked
      ? [...new Set([...current, id])]
      : current.filter((item) => item !== id),
    )
  }

  async function download() {
    if (generating || !confirmed ||
        selected.length === 0 || selected.length > 5) return

    setError('')
    setNotice('')
    setGenerating(true)

    try {
      const archive = await api.recoveryPackage(
        workspaceId,
        graph.id,
        simulation.id,
        selected,
        confirmed,
      )

      const objectUrl = URL.createObjectURL(archive)
      const anchor = document.createElement('a')

      try {
        anchor.href = objectUrl
        anchor.download = `exitdrill-recovery-${simulation.id}.zip`
        document.body.appendChild(anchor)
        anchor.click()

        setNotice(
          `ZIP archive received (${(archive.size / 1024).toFixed(1)} KB). ` +
          'Check your browser downloads to confirm it was saved.',
        )

        setConfirmed(false)
      } finally {
        anchor.remove()
        window.setTimeout(() => URL.revokeObjectURL(objectUrl), 30000)
      }
    } catch (err) {
      setError(message(err))
    } finally {
      setGenerating(false)
    }
  }

  return (
    <>
      <Link
        className="back-link"
        to={`/drills/${graph.id}/${simulation.id}`}
      >
        <ArrowLeft size={17} /> Back to disruption result
      </Link>

      <header className="page-header">
        <div>
          <h1>Configure recovery package</h1>
          <p>
            {simulation.name} · {formatDate(simulation.created_at)}
          </p>
        </div>
      </header>

      {error && <ErrorMessage error={error} />}

      <section className="panel">
        <h2>Recovery workspace summary</h2>

        <div className="policy-rule-grid">
          <div className="policy-rule-card">
            <span>Dependency map</span>
            <strong>{graph.name}</strong>
          </div>

          <div className="policy-rule-card">
            <span>Simulation type</span>
            <strong>Evidence-linked disruption</strong>
          </div>

          <div className="policy-rule-card">
            <span>Datasets selected</span>
            <strong>{selected.length} / 5</strong>
          </div>

          <div className="policy-rule-card">
            <span>Selected dataset records</span>
            <strong>
              {recordCount === null
                ? 'Metadata unavailable'
                : recordCount.toLocaleString()}
            </strong>
          </div>
        </div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <h2>Select recovery datasets</h2>
          <span>{selected.length} selected</span>
        </div>

        <p className="graph-help">
          Only datasets linked to this saved dependency map can be
          selected. The complete imported records of selected datasets
          will be included, not just preview rows.
        </p>

        {options.length === 0 && (
          <Empty>
            This dependency map has no linked imported datasets.
            Create a revised map with linked datasets and run another drill.
          </Empty>
        )}

        <div className="package-dataset-grid">
          {options.map((option) => (
            <article
              key={option.id}
              className={`package-dataset-card ${
                selected.includes(option.id) ? 'selected' : ''
              }`}
            >
              <label className="package-dataset-header">
                <Database size={22} />

                <strong>
                  {option.dataset?.name ?? option.nodes[0].label}
                </strong>

                <input
                  type="checkbox"
                  checked={selected.includes(option.id)}
                  disabled={
                    generating ||
                    (!selected.includes(option.id) && selected.length >= 5)
                  }
                  onChange={(event) => toggleDataset(
                    option.id, event.target.checked,
                  )}
                />
              </label>

              <div className="package-dataset-meta">
                {option.dataset ? (
                  <>
                    <span>{option.dataset.source_system}</span>
                    <span>
                      {option.dataset.row_count.toLocaleString()} records
                    </span>
                  </>
                ) : (
                  <span>Dataset metadata not loaded in the catalogue.</span>
                )}
              </div>

              {option.nodes.map((node) => {
                const decision = evidence.decisions.find(
                  (item) => item.node_id === node.id,
                )

                const impact = simulation.result.nodes.find(
                  (item) => item.node_id === node.id,
                )

                return (
                  <div key={node.id} className="package-evidence-state">
                    <strong>{node.label}</strong>

                    <div className="section-heading">
                      <small>Historical evidence state</small>
                      <Status value={decision?.effective_state ?? 'unknown'} />
                    </div>

                    <div className="section-heading">
                      <small>During disruption</small>
                      <Status value={impact?.scenario.status ?? 'unknown'} />
                    </div>

                    {decision && (
                      <p className="graph-help">{decision.reason}</p>
                    )}
                  </div>
                )
              })}

              <Link
                className="back-link"
                to={`/datasets/${option.id}`}
                target="_blank"
                rel="noopener noreferrer"
              >
                Inspect imported dataset
              </Link>
            </article>
          ))}
        </div>
      </section>

      <section className="panel">
        <h2>Package contents</h2>

        <div className="package-content-grid">
          <article className="package-content-item">
            <FileText size={23} />
            <div>
              <strong>Offline HTML workspace</strong>
              <p>Browse selected recovery datasets locally.</p>
            </div>
          </article>

          <article className="package-content-item">
            <FileJson size={23} />
            <div>
              <strong>Selected dataset records</strong>
              <p>Full normalised data exports and record previews.</p>
            </div>
          </article>

          <article className="package-content-item">
            <FileText size={23} />
            <div>
              <strong>Business impact report</strong>
              <p>Historical disruption results and dependency information.</p>
            </div>
          </article>

          <article className="package-content-item">
            <ShieldCheck size={23} />
            <div>
              <strong>Integrity manifest</strong>
              <p>File checksums for checking package integrity.</p>
            </div>
          </article>
        </div>
      </section>

      <section className="panel">
        <h2>Export confirmation</h2>

        <div className="limitation">
          The archive is not encrypted. It may contain full selected
          datasets and business metadata. Historical failed or unknown
          verification evidence must not be treated as proof that data
          is ready for operational recovery.
        </div>

        <p className="graph-help">
          Use synthetic demonstration data only at this development stage.
          Authentication and access control have not yet been implemented.
        </p>

        <label className="package-confirmation">
          <input
            type="checkbox"
            checked={confirmed}
            disabled={generating || selected.length === 0}
            onChange={(event) => setConfirmed(event.target.checked)}
          />

          <span>
            I confirm that I am selecting synthetic demonstration data
            and understand that the generated ZIP contains unencrypted
            records and historical recovery information.
          </span>
        </label>
      </section>

      {notice && (
        <div className="export-notice" role="status">
          <Archive size={21} />
          <span>{notice}</span>
        </div>
      )}

      <div className="form-actions">
        <Link
          className="button secondary"
          to={`/drills/packages?graph=${graph.id}`}
        >
          Back to recovery packages
        </Link>

        <button
          type="button"
          className="button primary"
          disabled={generating || !confirmed || selected.length === 0}
          onClick={download}
        >
          <Download size={18} />
          {generating ? 'Generating archive...' : 'Download recovery package'}
        </button>
      </div>
    </>
  )
}

export default function RecoveryPackageExport({
  workspaceId,
}: {
  workspaceId: string
}) {
  const { graphId = '', simulationId = '' } = useParams()

  const loader = useCallback(
    async (signal: AbortSignal) => {
      const [graph, simulation, datasets] = await Promise.all([
        api.graph(workspaceId, graphId, signal),
        api.simulation(workspaceId, graphId, simulationId, signal),
        api.datasets(workspaceId, signal),
      ])

      if (!simulation.engine_version.startsWith('evidence-linked')) {
        throw new Error(
          'Recovery packages require an evidence-linked disruption drill.',
        )
      }

      const evidence = await api.evidenceSimulation(
        workspaceId, graphId, simulationId, signal,
      )

      return { graph, evidence, datasets }
    },
    [workspaceId, graphId, simulationId],
  )

  const { data, loading, error } = useLoad(loader)

  if (loading) return <p>Preparing recovery package configuration...</p>

  if (error) {
    return (
      <>
        <Link to="/drills/packages" className="back-link">
          <ArrowLeft size={17} /> Recovery packages
        </Link>
        <ErrorMessage error={error} />
      </>
    )
  }

  if (!data) return null

  return (
    <ExportForm
      key={`${workspaceId}:${graphId}:${simulationId}`}
      workspaceId={workspaceId}
      graph={data.graph}
      evidence={data.evidence}
      datasets={data.datasets}
    />
  )
}
