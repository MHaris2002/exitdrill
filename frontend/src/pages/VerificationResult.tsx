import { PermissionGate } from '../access/RequirePermission'
import { useCallback, useState } from 'react'
import { useParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import {
  ArrowLeft,
  CheckCircle,
  AlertCircle,
  HelpCircle,
  Play,
} from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage, Metric, Status } from '../components/ui'
import PolicyRules from '../components/PolicyRules'
import { formatDate } from '../utils'

function SampleRecord({
  workspaceId,
  datasetId,
  rowNumber,
}: {
  workspaceId: string
  datasetId: string
  rowNumber: number
}) {
  const loader = useCallback(
    (signal: AbortSignal) => api.datasetRecords(
      workspaceId, datasetId, rowNumber - 1, 1, signal,
    ),
    [workspaceId, datasetId, rowNumber],
  )

  const { data, error, loading } = useLoad(loader)
  const record = data?.records.find(
    (item) => item.row_number === rowNumber,
  )

  if (loading) return <p>Loading sample record...</p>
  if (error) return <ErrorMessage error={error} />

  if (!record) {
    return <p>This sample record is unavailable.</p>
  }

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Column</th>
            <th>Imported value</th>
          </tr>
        </thead>

        <tbody>
          {Object.entries(record.data).map(([column, value]) => (
            <tr key={column}>
              <td>{column}</td>
              <td>
                {value === null || String(value).trim() === ''
                  ? <span className="danger-text">Missing value</span>
                  : String(value)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function VerificationResult({
  workspaceId,
}: {
  workspaceId: string
}) {
  const { policyId = '', runId = '' } = useParams()

  const [sample, setSample] = useState<{
    datasetId: string
    rowNumber: number
  } | null>(null)

  const loader = useCallback(
    async (signal: AbortSignal) => {
      const [run, policy] = await Promise.all([
        api.recoveryRun(workspaceId, policyId, runId, signal),
        api.recoveryPolicy(workspaceId, policyId, signal),
      ])

      return { run, policy }
    },
    [workspaceId, policyId, runId],
  )

  const { data, error, loading } = useLoad(loader)

  if (loading) return <p>Loading verification result...</p>
  if (error) return <ErrorMessage error={error} />
  if (!data) return null

  const { run, policy } = data

  const resultText = {
    pass: 'All configured verification checks passed.',
    fail: 'One or more recovery requirements were not satisfied.',
    unknown: 'Available evidence was insufficient to determine readiness.',
  }[run.overall_status]

  return (
    <>
      <Link to={`/policies/${policyId}`} className="back-link">
        <ArrowLeft size={17} /> Back to policy
      </Link>

      <header className="page-header">
        <div>
          <h1>Recovery verification result</h1>
          <p>{policy.name} · {formatDate(run.evaluated_at)}</p>
        </div>

        <Link
          className="button primary"
          to={`/policies/${policyId}/runs/new`}
        >
          <Play size={17} /> New verification
        </Link>
      </header>

      <section className={`verification-banner ${run.overall_status}`}>
        <div>
          <h2>Overall recovery verification</h2>
          <p>{resultText}</p>
        </div>
        <Status value={run.overall_status} />
      </section>

      <div className="metrics-grid">
        <Metric
          label="Passed checks"
          value={run.result.passed_checks}
          icon={<CheckCircle size={22} />}
        />
        <Metric
          label="Failed checks"
          value={run.result.failed_checks}
          icon={<AlertCircle size={22} />}
        />
        <Metric
          label="Unknown checks"
          value={run.result.unknown_checks}
          icon={<HelpCircle size={22} />}
        />
      </div>

      <section className="panel">
        <h2>Verification checks</h2>

        <div className="verification-check-list">
          {run.result.checks.map((check) => (
            <article
              key={check.check_id}
              className={`verification-check ${check.status}`}
            >
              <div className="section-heading">
                <strong className="check-title">
                  {check.check_id.replaceAll('_', ' ')}
                </strong>

                <Status value={check.status} />
              </div>

              <p>{check.detail}</p>

              <div className="check-counts">
                <span>
                  Items checked: <strong>{check.checked_count ?? '—'}</strong>
                </span>
                <span>
                  Issues found: <strong>{check.issue_count ?? '—'}</strong>
                </span>
              </div>

              <PermissionGate permission="records:read">{check.sample_row_numbers.length > 0 && (
                <div>
                  <p className="graph-help">Example affected records</p>

                  <div className="map-card-actions">
                    {check.sample_row_numbers.map((number) => (
                      <button
                        type="button"
                        key={number}
                        className="button secondary"
                        disabled={!check.sample_dataset_id}
                        onClick={() => {
                          if (check.sample_dataset_id) {
                            setSample({
                              datasetId: check.sample_dataset_id,
                              rowNumber: number,
                            })
                          }
                        }}
                      >
                        Record {number}
                      </button>
                    ))}
                  </div>
                </div>
              )}</PermissionGate>
            </article>
          ))}
        </div>
      </section>

      {sample && (
        <section className="panel" aria-live="polite">
          <div className="section-heading">
            <h2>Sample record {sample.rowNumber}</h2>
            <button
              type="button"
              className="button secondary"
              onClick={() => setSample(null)}
            >
              Close preview
            </button>
          </div>

          <PermissionGate permission="records:read"><SampleRecord
            key={`${sample.datasetId}:${sample.rowNumber}`}
            workspaceId={workspaceId}
            datasetId={sample.datasetId}
            rowNumber={sample.rowNumber}
          /></PermissionGate>

          <Link
            className="back-link"
            to={`/datasets/${sample.datasetId}`}
          >
            Open source dataset
          </Link>
        </section>
      )}

      <section className="panel">
        <h2>Recovery evidence</h2>

        <div className="verification-check-list">
          {run.evidence.map((evidence, index) => (
            <article
              key={`${evidence.role}:${evidence.dataset_id}:${index}`}
              className="graph-item"
            >
              <div className="section-heading">
                <strong>{evidence.source_system}</strong>
                <span className="node-type-tag dataset">
                  {evidence.role}
                </span>
              </div>

              <span>
                {evidence.row_count.toLocaleString()} imported records
              </span>

              <span>
                Snapshot: {evidence.snapshot_at
                  ? formatDate(evidence.snapshot_at)
                  : 'Not declared'}
              </span>

              <span>Imported: {formatDate(evidence.imported_at)}</span>

              <div>
                <small>Imported file checksum (SHA-256)</small>
                <div className="checksum">{evidence.checksum}</div>
              </div>

              <Link
                to={`/datasets/${evidence.dataset_id}`}
                className="back-link"
              >
                Inspect dataset
              </Link>
            </article>
          ))}
        </div>
      </section>

      <section className="panel">
        <details>
          <summary className="policy-snapshot-heading">
            View historical policy configuration
          </summary>
          <PolicyRules config={run.policy_snapshot} />
        </details>

        <p className="graph-help">
          Engine version: {run.engine_version}
        </p>
      </section>

      <p className="limitation">{run.result.limitation}</p>
    </>
  )
}
