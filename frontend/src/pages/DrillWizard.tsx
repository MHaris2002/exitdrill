import { useCallback, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import {
  ArrowLeft,
  ArrowRight,
  Play,
  Network,
  ShieldCheck,
} from 'lucide-react'
import { api } from '../api'
import type {
  Availability,
  GraphDetail,
  RecoveryPolicy,
  EvidenceLink,
} from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage, Empty } from '../components/ui'
import EvidencePicker from '../components/EvidencePicker'
import type { EvidenceSelection } from '../components/EvidencePicker'
import { message } from '../utils'

const stages = [
  'Scenario',
  'Baseline',
  'Recovery evidence',
  'Review',
]

type DrillMode = 'model' | 'evidence'

function WizardBody({
  workspaceId,
  graph,
  policies,
}: {
  workspaceId: string
  graph: GraphDetail
  policies: RecoveryPolicy[]
}) {
  const navigate = useNavigate()

  const [step, setStep] = useState(0)
  const [name, setName] = useState('')
  const [mode, setMode] = useState<DrillMode>('evidence')
  const [failures, setFailures] = useState<string[]>([])
  const [states, setStates] =
    useState<Record<string, Availability>>({})
  const [evidence, setEvidence] =
    useState<Record<string, EvidenceSelection>>({})
  const [maxAge, setMaxAge] = useState('1440')
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')

  const dependentIds = new Set(
    graph.requirements.map((group) => group.dependent_id),
  )

  const roots = graph.nodes.filter(
    (node) => !dependentIds.has(node.id),
  )

  const rootInputs = roots.filter(
    (node) => mode === 'model' || node.kind !== 'dataset',
  )

  const datasetNodes = graph.nodes.filter(
    (node) => node.kind === 'dataset',
  )

  const baselineStates: Record<string, Availability> =
    Object.fromEntries(
      rootInputs.map((node) => [
        node.id,
        states[node.id] ?? 'unknown',
      ]),
    )

  const evidenceLinks: EvidenceLink[] = datasetNodes.flatMap(
    (node) => {
      const selection = evidence[node.id]

      return selection?.policy_id && selection.run_id
        ? [{
            node_id: node.id,
            policy_id: selection.policy_id,
            run_id: selection.run_id,
          }]
        : []
    },
  )

  function validateEvidence() {
    if (mode !== 'evidence') return ''

    const age = Number(maxAge)

    if (!Number.isInteger(age) || age < 1 || age > 10080) {
      return 'Maximum evidence age must be between 1 and 10,080 minutes.'
    }

    if (datasetNodes.some((node) =>
      evidence[node.id]?.policy_id && !evidence[node.id]?.run_id,
    )) {
      return 'Complete the selected evidence links or clear their policies.'
    }

    return ''
  }

  function next() {
    setError('')

    if (step === 0 && (!name.trim() || !failures.length)) {
      setError('Enter a drill name and select at least one failure.')
      return
    }

    if (step === 2) {
      const problem = validateEvidence()

      if (problem) {
        setError(problem)
        return
      }
    }

    setStep((value) => Math.min(value + 1, 3))
  }

  async function execute() {
    if (running) return

    setError('')

    if (!name.trim() || !failures.length) {
      setError('A drill name and simulated failure are required.')
      return
    }

    const problem = validateEvidence()

    if (problem) {
      setError(problem)
      return
    }

    const scenario = {
      name: name.trim(),
      failed_node_ids: failures,
      baseline_states: baselineStates,
    }

    setRunning(true)

    try {
      const simulation = mode === 'evidence'
        ? (await api.createEvidenceSimulation(
            workspaceId,
            graph.id,
            {
              ...scenario,
              evidence_links: evidenceLinks,
              max_evidence_age_minutes: Number(maxAge),
            },
          )).simulation
        : await api.createSimulation(
            workspaceId, graph.id, scenario,
          )

      navigate(`/drills/${graph.id}/${simulation.id}`)
    } catch (err) {
      setError(message(err))
    } finally {
      setRunning(false)
    }
  }

  return (
    <>
      <section className="panel">
        <div className="wizard-progress">
          {stages.map((stage, index) => (
            <div
              key={stage}
              className={`wizard-stage ${
                index === step
                  ? 'current'
                  : index < step
                    ? 'complete'
                    : ''
              }`}
              aria-current={index === step ? 'step' : undefined}
            >
              <span>{index + 1}</span>
              <strong>{stage}</strong>
            </div>
          ))}
        </div>
      </section>

      {error && <ErrorMessage error={error} />}

      <fieldset className="policy-form" disabled={running}>
        {step === 0 && (
          <>
            <section className="panel">
              <h2>Configure disruption scenario</h2>

              <label className="field-label">
                Drill name
                <input
                  value={name}
                  maxLength={150}
                  onChange={(event) => setName(event.target.value)}
                  placeholder="CRM outage resilience drill"
                />
              </label>

              <div className="candidate-grid">
                <label className={`candidate-card ${
                  mode === 'model' ? 'selected' : ''
                }`}>
                  <input
                    type="radio"
                    name="drill-mode"
                    checked={mode === 'model'}
                    onChange={() => setMode('model')}
                  />
                  <Network size={24} />
                  <strong>Model-only simulation</strong>
                  <span>
                    Assess disruption using declared availability assumptions.
                  </span>
                </label>

                <label className={`candidate-card ${
                  mode === 'evidence' ? 'selected' : ''
                }`}>
                  <input
                    type="radio"
                    name="drill-mode"
                    checked={mode === 'evidence'}
                    onChange={() => setMode('evidence')}
                  />
                  <ShieldCheck size={24} />
                  <strong>Evidence-linked simulation</strong>
                  <span>
                    Include recorded verification evidence for data backups.
                  </span>
                </label>
              </div>
            </section>

            <section className="panel">
              <h2>Select simulated failures</h2>

              <p className="graph-help">
                Selected components will be forced unavailable in the
                hypothetical scenario only.
              </p>

              <div className="candidate-grid">
                {graph.nodes.map((node) => (
                  <label
                    key={node.id}
                    className={`failure-card ${
                      failures.includes(node.id) ? 'selected' : ''
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={failures.includes(node.id)}
                      onChange={(event) => {
                        const checked = event.target.checked
                        setFailures((current) => checked
                          ? [...current, node.id]
                          : current.filter((id) => id !== node.id),
                        )
                      }}
                    />

                    <span className={`node-type-tag ${node.kind}`}>
                      {node.kind}
                    </span>
                    <strong>{node.label}</strong>
                    {node.critical && (
                      <small className="danger-text">Critical process</small>
                    )}
                  </label>
                ))}
              </div>
            </section>
          </>
        )}

        {step === 1 && (
          <section className="panel">
            <h2>Configure baseline availability</h2>

            <p className="graph-help">
              Set the assumed availability of root components before
              the simulated disruption. Unknown is the default.
              Dependent components are evaluated by the graph engine.
            </p>

            <div className="graph-item-grid">
              {rootInputs.map((node) => (
                <article key={node.id} className="graph-item">
                  <span className={`node-type-tag ${node.kind}`}>
                    {node.kind}
                  </span>
                  <strong>{node.label}</strong>

                  <label className="field-label">
                    Baseline state
                    <select
                      value={states[node.id] ?? 'unknown'}
                      onChange={(event) => setStates((current) => ({
                        ...current,
                        [node.id]: event.target.value as Availability,
                      }))}
                    >
                      <option value="unknown">Unknown</option>
                      <option value="available">Available</option>
                      <option value="unavailable">Unavailable</option>
                    </select>
                  </label>
                </article>
              ))}
            </div>

            {mode === 'evidence' && (
              <p className="limitation">
                Dataset availability will be determined by the
                evidence-linked simulation engine. It is not manually
                overridden in this mode.
              </p>
            )}

            {rootInputs.length === 0 && (
              <p>No manually configurable root components.</p>
            )}
          </section>
        )}

        {step === 2 && (
          <section className="panel">
            <h2>Recovery evidence</h2>

            {mode === 'model' ? (
              <p>
                This is a model-only drill. Recovery verification
                evidence will not be applied.
              </p>
            ) : (
              <>
                <label className="field-label">
                  Maximum verification evidence age in minutes
                  <input
                    type="number"
                    min="1"
                    max="10080"
                    value={maxAge}
                    onChange={(event) => setMaxAge(event.target.value)}
                  />
                </label>

                <p className="graph-help">
                  Evidence older than the configured limit may
                  be treated as unknown.
                </p>

                <div className="graph-item-grid">
                  {datasetNodes.map((node) => (
                    <EvidencePicker
                      key={node.id}
                      workspaceId={workspaceId}
                      node={node}
                      policies={policies}
                      selection={evidence[node.id] ?? {
                        policy_id: '',
                        run_id: '',
                      }}
                      onChange={(selection) => setEvidence((current) => ({
                        ...current,
                        [node.id]: selection,
                      }))}
                    />
                  ))}
                </div>

                {datasetNodes.length === 0 && (
                  <p>No dataset components are defined in this map.</p>
                )}
              </>
            )}
          </section>
        )}

        {step === 3 && (
          <section className="panel">
            <h2>Review disruption scenario</h2>

            <div className="policy-rule-grid">
              <div className="policy-rule-card">
                <span>Drill name</span>
                <strong>{name}</strong>
              </div>

              <div className="policy-rule-card">
                <span>Dependency map</span>
                <strong>{graph.name}</strong>
              </div>

              <div className="policy-rule-card">
                <span>Simulation mode</span>
                <strong>
                  {mode === 'evidence' ? 'Evidence-linked' : 'Model-only'}
                </strong>
              </div>

              <div className="policy-rule-card">
                <span>Linked recovery evidence</span>
                <strong>
                  {mode === 'evidence' ? evidenceLinks.length : 'Not used'}
                </strong>
              </div>
            </div>

            <h3>Simulated failures</h3>
            <div className="column-tags">
              {graph.nodes.filter(
                (node) => failures.includes(node.id),
              ).map((node) => (
                <span key={node.id}>{node.label}</span>
              ))}
            </div>

            <h3>Declared baseline states</h3>

            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Component</th>
                    <th>Assumed state</th>
                  </tr>
                </thead>

                <tbody>
                  {rootInputs.map((node) => (
                    <tr key={node.id}>
                      <td>{node.label}</td>
                      <td>{baselineStates[node.id]}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {mode === 'evidence' && (
              <p className="graph-help">
                Verification evidence age limit: {maxAge} minutes.
              </p>
            )}

            <p className="limitation">
              This is a modelled disruption exercise. No live systems
              will be contacted, disabled or modified. Results are not
              independent proof of operational recovery.
            </p>
          </section>
        )}
      </fieldset>

      <div className="form-actions wizard-actions">
        {step === 0 ? (
          <Link
            to={`/drills?graph=${graph.id}`}
            className="button secondary"
          >
            Cancel
          </Link>
        ) : (
          <button
            type="button"
            className="button secondary"
            disabled={running}
            onClick={() => {
              setError('')
              setStep((value) => value - 1)
            }}
          >
            <ArrowLeft size={17} /> Back
          </button>
        )}

        {step < 3 ? (
          <button
            type="button"
            className="button primary"
            onClick={next}
          >
            Continue <ArrowRight size={17} />
          </button>
        ) : (
          <button
            type="button"
            className="button primary"
            disabled={running}
            onClick={execute}
          >
            <Play size={17} />
            {running ? 'Executing...' : 'Execute disruption drill'}
          </button>
        )}
      </div>
    </>
  )
}

function GraphWizard({
  workspaceId,
  graphId,
  policies,
}: {
  workspaceId: string
  graphId: string
  policies: RecoveryPolicy[]
}) {
  const loader = useCallback(
    (signal: AbortSignal) => api.graph(
      workspaceId, graphId, signal,
    ),
    [workspaceId, graphId],
  )

  const { data, loading, error } = useLoad(loader)

  if (loading) return <p>Loading dependency map...</p>
  if (error) return <ErrorMessage error={error} />
  if (!data) return null

  return (
    <WizardBody
      key={data.id}
      workspaceId={workspaceId}
      graph={data}
      policies={policies}
    />
  )
}

export default function DrillWizard({
  workspaceId,
}: {
  workspaceId: string
}) {
  const [params, setParams] = useSearchParams()

  const loader = useCallback(
    async (signal: AbortSignal) => {
      const [graphs, policies] = await Promise.all([
        api.graphs(workspaceId, signal),
        api.policies(workspaceId, signal),
      ])

      return { graphs, policies }
    },
    [workspaceId],
  )

  const { data, error, loading } = useLoad(loader)

  if (loading) return <p>Loading disruption wizard...</p>
  if (error) return <ErrorMessage error={error} />
  if (!data) return null

  const selected = data.graphs.find(
    (graph) => graph.id === params.get('graph'),
  ) ?? data.graphs[0]

  return (
    <>
      <Link to="/drills" className="back-link">
        <ArrowLeft size={17} /> Disruption drills
      </Link>

      <header className="page-header">
        <div>
          <h1>Create disruption drill</h1>
          <p>Model an operational disruption without affecting live systems.</p>
        </div>
      </header>

      {selected ? (
        <>
          <section className="panel">
            <label className="field-label">
              Business dependency map
              <select
                value={selected.id}
                onChange={(event) => {
                  const graphId = event.target.value
                  if (window.confirm(
                    'Changing maps resets the current drill configuration. Continue?',
                  )) {
                    setParams({ graph: graphId })
                  }
                }}
              >
                {data.graphs.map((graph) => (
                  <option key={graph.id} value={graph.id}>
                    {graph.name}
                  </option>
                ))}
              </select>
            </label>
          </section>

          <GraphWizard
            key={selected.id}
            workspaceId={workspaceId}
            graphId={selected.id}
            policies={data.policies}
          />
        </>
      ) : (
        <Empty>
          Create a dependency map before configuring a disruption drill.
          <Link to="/dependencies/new"> Create map</Link>
        </Empty>
      )}
    </>
  )
}
