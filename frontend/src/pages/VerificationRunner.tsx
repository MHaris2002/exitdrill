import { useCallback, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import { ArrowLeft, Play, Database } from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage, Empty } from '../components/ui'
import PolicyRules from '../components/PolicyRules'
import { formatDate, message } from '../utils'

export default function VerificationRunner({
  workspaceId,
}: {
  workspaceId: string
}) {
  const { policyId = '' } = useParams()
  const navigate = useNavigate()

  const [datasetId, setDatasetId] = useState('')
  const [running, setRunning] = useState(false)
  const [executionError, setExecutionError] = useState('')

  const loader = useCallback(
    async (signal: AbortSignal) => {
      const [policy, datasets] = await Promise.all([
        api.recoveryPolicy(workspaceId, policyId, signal),
        api.datasets(workspaceId, signal),
      ])

      return { policy, datasets }
    },
    [workspaceId, policyId],
  )

  const { data, loading, error } = useLoad(loader)

  if (loading) return <p>Loading verification runner...</p>
  if (error) return <ErrorMessage error={error} />
  if (!data) return null

  const { policy, datasets } = data

  const referenceIds = new Set(
    policy.config.relationships.map(
      (rule) => rule.reference_dataset_id,
    ),
  )

  const candidates = datasets.filter(
    (dataset) => !referenceIds.has(dataset.id),
  )

  async function execute() {
    if (running || !datasetId ||
        !candidates.some((dataset) => dataset.id === datasetId)) return

    setRunning(true)
    setExecutionError('')

    try {
      const run = await api.executeRecovery(
        workspaceId, policyId, datasetId,
      )

      navigate(`/policies/${policyId}/runs/${run.id}`)
    } catch (err) {
      setExecutionError(message(err))
    } finally {
      setRunning(false)
    }
  }

  return (
    <>
      <Link to={`/policies/${policyId}`} className="back-link">
        <ArrowLeft size={17} /> Back to policy
      </Link>

      <header className="page-header">
        <div>
          <h1>Run recovery verification</h1>
          <p>{policy.name}</p>
        </div>
      </header>

      {executionError && <ErrorMessage error={executionError} />}

      <section className="panel">
        <h2>Select candidate dataset</h2>
        <p className="graph-help">
          Choose the recovered data export you want to verify.
        </p>

        {candidates.length === 0 && (
          <Empty>No eligible candidate datasets are available.</Empty>
        )}

        <div className="candidate-grid">
          {candidates.map((dataset) => (
            <label
              key={dataset.id}
              className={`candidate-card ${
                datasetId === dataset.id ? 'selected' : ''
              }`}
            >
              <input
                type="radio"
                name="candidate"
                value={dataset.id}
                checked={datasetId === dataset.id}
                disabled={running}
                onChange={() => setDatasetId(dataset.id)}
              />

              <Database size={22} />

              <strong>{dataset.name}</strong>
              <span>{dataset.source_system}</span>
              <span>{dataset.row_count.toLocaleString()} records</span>

              <small>
                Imported {formatDate(dataset.imported_at)}
              </small>
            </label>
          ))}
        </div>

        <p className="graph-help">
          Reference datasets cannot also serve as the candidate
          in this verification run.
        </p>
      </section>

      <section className="panel">
        <h2>Rules to be executed</h2>
        <PolicyRules config={policy.config} />
      </section>

      <div className="form-actions">
        <Link
          className="button secondary"
          to={`/policies/${policyId}`}
        >
          Cancel
        </Link>

        <button
          type="button"
          className="button primary"
          disabled={!datasetId || running}
          onClick={execute}
        >
          <Play size={18} />
          {running ? 'Verifying data...' : 'Execute verification'}
        </button>
      </div>
    </>
  )
}
