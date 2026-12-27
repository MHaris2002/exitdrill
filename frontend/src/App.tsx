import { useEffect, useState } from 'react'

import type {
  FormEvent,
  ReactNode,
} from 'react'

import {
  Activity,
  Database,
  Download,
  LayoutDashboard,
  Network,
  Plus,
  RefreshCw,
  ShieldCheck,
  CircleAlert,
} from 'lucide-react'

import { api } from './api'

import type {
  Workspace,
  Dataset,
  DependencyGraph,
  RecoveryPolicy,
  SimulationSummary,
  Simulation,
  EvidenceDecision,
  StatusCounts,
} from './api'


function message(error: unknown) {
  return error instanceof Error
    ? error.message
    : 'An unexpected error occurred'
}


function formatDate(value: string) {
  const date = new Date(value)

  return Number.isNaN(date.getTime())
    ? 'Unknown'
    : date.toLocaleString('en-GB', {
        dateStyle: 'medium',
        timeStyle: 'short',
      })
}


function availability(counts: StatusCounts) {
  return counts.total
    ? `${Math.round(
        counts.available / counts.total * 100
      )}%`
    : 'N/A'
}


function Status({ value }: { value: string }) {

  const colour =
    value === 'available' || value === 'pass'
      ? 'green'
      : value === 'unavailable' || value === 'fail'
        ? 'red'
        : 'amber'

  return (
    <span className={`status ${colour}`}>
      {value}
    </span>
  )
}


function ErrorMessage({
  error,
}: {
  error: string
}) {
  return (
    <div className="error" role="alert">
      <CircleAlert size={18} />
      {error}
    </div>
  )
}


function Empty({ children }: {
  children: ReactNode
}) {
  return <div className="empty">{children}</div>
}


function Metric({
  label,
  value,
  icon,
}: {
  label: string
  value: number
  icon: ReactNode
}) {
  return (
    <article className="metric">
      <div className="metric-icon">{icon}</div>
      <div className="metric-label">{label}</div>
      <strong>
        {value >= 100 ? '100+' : value}
      </strong>
    </article>
  )
}


function DrillDetails({
  workspaceId,
  graphId,
  run,
}: {
  workspaceId: string
  graphId: string
  run: SimulationSummary
}) {

  const [data, setData] =
    useState<Simulation | null>(null)

  const [decisions, setDecisions] =
    useState<EvidenceDecision[]>([])

  const [error, setError] = useState('')

  useEffect(() => {

    const controller = new AbortController()

    async function load() {

      try {

        if (
          run.engine_version.startsWith(
            'evidence-linked'
          )
        ) {
          const saved =
            await api.evidenceSimulation(
              workspaceId,
              graphId,
              run.id,
              controller.signal,
            )

          if (!controller.signal.aborted) {
            setData(saved.simulation)
            setDecisions(saved.decisions)
          }

        } else {

          const saved = await api.simulation(
            workspaceId,
            graphId,
            run.id,
            controller.signal,
          )

          if (!controller.signal.aborted) {
            setData(saved)
          }
        }

      } catch (error) {

        if (!controller.signal.aborted) {
          setError(message(error))
        }
      }
    }

    void load()

    return () => controller.abort()

  }, [workspaceId, graphId, run.id, run.engine_version])

  if (error) {
    return <ErrorMessage error={error} />
  }

  if (!data) {
    return <Empty>Loading simulation...</Empty>
  }

  const critical =
    data.result.critical_processes

  const disrupted =
    critical.available_to_unavailable.length

  return (
    <div className="drill-details">

      <div className="section-heading">

        <div>
          <h3>{data.name}</h3>
          <p>{formatDate(data.created_at)}</p>
        </div>

        <a
          className="button secondary"
          href={api.reportUrl(
            workspaceId,
            graphId,
            data.id,
          )}
          download
        >
          <Download size={16} />
          Download report
        </a>

      </div>

      <div className="impact-grid">

        {[
          {
            name: 'Baseline availability',
            counts: critical.baseline,
          },
          {
            name: 'During disruption',
            counts: critical.scenario,
          },
        ].map(({ name, counts }) => (

          <div className="impact-card" key={name}>

            <span>{name}</span>

            <strong>{availability(counts)}</strong>

            <div className="availability-bar">

              {counts.total > 0 && (
                <>
                  <div
                    className="available-segment"
                    style={{
                      width: `${counts.available / counts.total * 100}%`,
                    }}
                  />

                  <div
                    className="unavailable-segment"
                    style={{
                      width: `${counts.unavailable / counts.total * 100}%`,
                    }}
                  />

                  <div
                    className="unknown-segment"
                    style={{
                      width: `${counts.unknown / counts.total * 100}%`,
                    }}
                  />
                </>
              )}

            </div>

            <small>
              {counts.available} available ·
              {' '}{counts.unavailable} unavailable ·
              {' '}{counts.unknown} unknown
            </small>

          </div>

        ))}

      </div>

      {disrupted > 0 && (
        <div className="impact-alert">
          <CircleAlert size={20} />
          <span>
            {disrupted} critical process
            {disrupted === 1 ? '' : 'es'}
            {' '}became unavailable in this simulation.
          </span>
        </div>
      )}

      <h4>Dependency impact</h4>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Component</th>
              <th>Baseline</th>
              <th>Scenario</th>
              <th>Impact</th>
            </tr>
          </thead>

          <tbody>

            {data.result.nodes.map(node => (
              <tr key={node.node_id}>

                <td>
                  <strong>{node.label}</strong>

                  {node.critical && (
                    <small className="critical-label">
                      Critical process
                    </small>
                  )}
                </td>

                <td>
                  <Status value={node.baseline.status} />
                </td>

                <td>
                  <Status value={node.scenario.status} />
                </td>

                <td>
                  {node.forced_failure
                    ? 'Simulated failure'
                    : node.transition !== 'unchanged'
                      ? 'Cascading impact'
                      : 'Unchanged'}
                </td>

              </tr>
            ))}

          </tbody>
        </table>
      </div>

      {decisions.length > 0 && (
        <div className="evidence-section">

          <h4>Recovery evidence</h4>

          {decisions.map(decision => (
            <article
              className="evidence-row"
              key={decision.node_id}
            >

              <div>
                <strong>{decision.node_id}</strong>
                <p>{decision.reason}</p>
              </div>

              <Status value={decision.effective_state} />

            </article>
          ))}

        </div>
      )}

      <p className="limitation">
        {data.result.assumption}
      </p>

    </div>
  )
}


function DrillHistory({
  workspaceId,
  graphId,
}: {
  workspaceId: string
  graphId: string
}) {

  const [runs, setRuns] =
    useState<SimulationSummary[] | null>(null)

  const [selectedId, setSelectedId] =
    useState('')

  const [error, setError] = useState('')

  useEffect(() => {

    const controller = new AbortController()

    api.simulations(
      workspaceId,
      graphId,
      controller.signal,
    )
      .then(items => {

        if (!controller.signal.aborted) {
          setRuns(items)
          setSelectedId(items[0]?.id ?? '')
        }

      })
      .catch(error => {
        if (!controller.signal.aborted) {
          setError(message(error))
        }
      })

    return () => controller.abort()

  }, [workspaceId, graphId])

  if (error) {
    return <ErrorMessage error={error} />
  }

  if (!runs) {
    return <Empty>Loading drill history...</Empty>
  }

  if (!runs.length) {
    return <Empty>No simulation runs for this graph.</Empty>
  }

  const selected = runs.find(
    run => run.id === selectedId
  )

  return (
    <>

      <label className="field-label">
        Select simulation

        <select
          value={selectedId}
          onChange={event =>
            setSelectedId(event.target.value)
          }
        >
          {runs.map(run => (
            <option key={run.id} value={run.id}>
              {run.name}
            </option>
          ))}
        </select>

      </label>

      {selected && (
        <DrillDetails
          key={selected.id}
          workspaceId={workspaceId}
          graphId={graphId}
          run={selected}
        />
      )}

    </>
  )
}


interface Overview {
  datasets: Dataset[]
  graphs: DependencyGraph[]
  policies: RecoveryPolicy[]
}


function Dashboard({
  workspace,
}: {
  workspace: Workspace
}) {

  const [data, setData] =
    useState<Overview | null>(null)

  const [graphId, setGraphId] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {

    const controller = new AbortController()

    Promise.all([
      api.datasets(workspace.id, controller.signal),
      api.graphs(workspace.id, controller.signal),
      api.policies(workspace.id, controller.signal),
    ])
      .then(([datasets, graphs, policies]) => {

        if (!controller.signal.aborted) {
          setData({ datasets, graphs, policies })
          setGraphId(graphs[0]?.id ?? '')
        }

      })
      .catch(error => {

        if (!controller.signal.aborted) {
          setError(message(error))
        }

      })

    return () => controller.abort()

  }, [workspace.id])

  if (error) {
    return <ErrorMessage error={error} />
  }

  if (!data) {
    return <Empty>Loading workspace...</Empty>
  }

  const graph = data.graphs.find(
    item => item.id === graphId
  )

  return (
    <>

      <section id="overview" className="page-heading">
        <h1>Operational resilience</h1>
        <p>
          Monitor business dependencies and
          assess continuity using recovery evidence.
        </p>
      </section>

      <div className="metrics-grid">

        <Metric
          label="Imported datasets"
          value={data.datasets.length}
          icon={<Database size={21} />}
        />

        <Metric
          label="Dependency maps"
          value={data.graphs.length}
          icon={<Network size={21} />}
        />

        <Metric
          label="Recovery policies"
          value={data.policies.length}
          icon={<ShieldCheck size={21} />}
        />

      </div>

      <section
        id="dependency-maps"
        className="panel"
      >

        <h2>Dependency maps</h2>

        {data.graphs.length > 0 ? (

          <div className="graph-list">

            {data.graphs.map(item => (

              <button
                key={item.id}
                onClick={() => setGraphId(item.id)}
                className={
                  `graph-card ${
                    item.id === graphId ? 'selected' : ''
                  }`
                }
              >
                <Network size={20} />

                <div>

                  <strong>{item.name}</strong>

                  <small>
                    {formatDate(item.created_at)}
                  </small>

                </div>

              </button>

            ))}

          </div>

        ) : (
          <Empty>No dependency maps available.</Empty>
        )}

      </section>

      <section id="drill-history" className="panel">

        <h2>Disruption intelligence</h2>

        {graph ? (
          <>
            <p className="muted">{graph.name}</p>

            <DrillHistory
              key={graph.id}
              workspaceId={workspace.id}
              graphId={graph.id}
            />
          </>
        ) : (
          <Empty>Select a dependency map.</Empty>
        )}

      </section>

      <div className="lower-grid">

        <section id="datasets" className="panel">

          <h2>Imported datasets</h2>

          {data.datasets.length === 0 ? (
            <Empty>No datasets imported yet.</Empty>
          ) : (

            <div className="table-wrap">

              <table>
                <thead>
                  <tr>
                    <th>Dataset</th>
                    <th>Source</th>
                    <th>Records</th>
                  </tr>
                </thead>

                <tbody>

                  {data.datasets.map(dataset => (

                    <tr key={dataset.id}>

                      <td>
                        <strong>{dataset.name}</strong>

                        <small>
                          {dataset.source_filename}
                        </small>

                      </td>

                      <td>{dataset.source_system}</td>
                      <td>{dataset.row_count}</td>

                    </tr>

                  ))}

                </tbody>
              </table>

            </div>

          )}

        </section>

        <section
          id="policies"
          className="panel"
        >

          <h2>Recovery policies</h2>

          {data.policies.length === 0 ? (
            <Empty>No recovery policies configured.</Empty>
          ) : (

            data.policies.map(policy => (

              <article
                key={policy.id}
                className="policy-row"
              >

                <ShieldCheck size={20} />

                <div>

                  <strong>{policy.name}</strong>

                  <small>
                    {formatDate(policy.created_at)}
                  </small>

                </div>

              </article>

            ))

          )}

        </section>

      </div>

    </>
  )
}


export default function App() {

  const [workspaces, setWorkspaces] =
    useState<Workspace[] | null>(null)

  const [workspaceId, setWorkspaceId] =
    useState('')

  const [revision, setRevision] =
    useState(0)

  const [error, setError] =
    useState('')

  const [creating, setCreating] =
    useState(false)

  const [name, setName] =
    useState('')

  const [saving, setSaving] =
    useState(false)

  const [createError, setCreateError] =
    useState('')

  useEffect(() => {

    const controller = new AbortController()

    api.workspaces(controller.signal)
      .then(items => {

        if (!controller.signal.aborted) {

          setWorkspaces(items)
          setError('')

          setWorkspaceId(current =>
            items.some(item => item.id === current)
              ? current
              : items[0]?.id ?? ''
          )
        }

      })
      .catch(error => {

        if (!controller.signal.aborted) {
          setError(message(error))
        }

      })

    return () => controller.abort()

  }, [revision])


  async function createWorkspace(
    event: FormEvent<HTMLFormElement>
  ) {

    event.preventDefault()

    if (!name.trim()) return

    setSaving(true)
    setCreateError('')

    try {

      const workspace =
        await api.createWorkspace(name.trim())

      setWorkspaces(current => [
        ...(current ?? []),
        workspace,
      ])

      setWorkspaceId(workspace.id)
      setName('')
      setCreating(false)

    } catch (error) {

      setCreateError(message(error))

    } finally {

      setSaving(false)
    }
  }

  const active = workspaces?.find(
    workspace => workspace.id === workspaceId
  )

  return (
    <div className="app">

      <aside className="sidebar">

        <div className="brand">

          <div className="brand-icon">
            <ShieldCheck size={26} />
          </div>

          <span>ExitDrill</span>

        </div>

        <nav>

          <a href="#overview">
            <LayoutDashboard size={18} />
            Overview
          </a>

          <a href="#dependency-maps">
            <Network size={18} />
            Dependency maps
          </a>

          <a href="#drill-history">
            <Activity size={18} />
            Drill history
          </a>

          <a href="#datasets">
            <Database size={18} />
            Datasets
          </a>

          <a href="#policies">
            <ShieldCheck size={18} />
            Recovery policies
          </a>

        </nav>

        <div className="sidebar-footer">
          Operational resilience platform
        </div>

      </aside>

      <main className="main">

        <header className="topbar">

          <div className="workspace-selector">

            <label htmlFor="workspace">
              Workspace
            </label>

            <select
              id="workspace"
              value={workspaceId}
              onChange={event =>
                setWorkspaceId(event.target.value)
              }
            >

              {!workspaces?.length && (
                <option value="">
                  No workspace
                </option>
              )}

              {workspaces?.map(workspace => (

                <option
                  key={workspace.id}
                  value={workspace.id}
                >
                  {workspace.name}
                </option>

              ))}

            </select>

          </div>

          <div className="header-actions">

            <span className="connection">

              <span className={
                `connection-dot ${
                  error ? 'offline' : workspaces ? 'online' : ''
                }`
              } />

              {error
                ? 'API unavailable'
                : workspaces
                  ? 'API connected'
                  : 'Connecting'}

            </span>

            <button
              className="button secondary"
              onClick={() =>
                setRevision(current => current + 1)
              }
            >
              <RefreshCw size={16} />
              Refresh
            </button>

            <button
              className="button primary"
              onClick={() =>
                setCreating(current => !current)
              }
            >
              <Plus size={17} />
              Workspace
            </button>

          </div>

        </header>

        <div className="content">

          {creating && (

            <form
              className="panel"
              onSubmit={createWorkspace}
            >

              <h2>Create workspace</h2>

              <label className="field-label">
                Business name

                <input
                  value={name}
                  onChange={event =>
                    setName(event.target.value)
                  }
                  required
                  maxLength={150}
                  placeholder="Business name"
                />

              </label>

              {createError && (
                <ErrorMessage error={createError} />
              )}

              <div className="form-actions">

                <button
                  className="button primary"
                  disabled={saving || !name.trim()}
                  type="submit"
                >
                  {saving ? 'Creating...' : 'Create'}
                </button>

                <button
                  type="button"
                  className="button secondary"
                  onClick={() => setCreating(false)}
                >
                  Cancel
                </button>

              </div>

            </form>

          )}

          {error && (
            <ErrorMessage error={error} />
          )}

          {!error && !workspaces && (
            <Empty>Connecting to ExitDrill...</Empty>
          )}

          {active && (

            <Dashboard
              key={`${active.id}:${revision}`}
              workspace={active}
            />

          )}

          {!error &&
            workspaces?.length === 0 && (
              <Empty>
                Create your first business workspace.
              </Empty>
            )}

        </div>

      </main>

    </div>
  )
}
