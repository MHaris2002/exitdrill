import { useCallback } from 'react'
import { AccessLink as Link } from '../access/AccessLink'
import { ShieldCheck } from 'lucide-react'
import { api } from '../api'
import type {
  GraphNodeSpec,
  RecoveryPolicy,
  RecoveryRunSummary,
} from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage, Status } from './ui'
import { formatDate } from '../utils'

export interface EvidenceSelection {
  policy_id: string
  run_id: string
}

export default function EvidencePicker({
  workspaceId,
  node,
  policies,
  selection,
  onChange,
}: {
  workspaceId: string
  node: GraphNodeSpec
  policies: RecoveryPolicy[]
  selection: EvidenceSelection
  onChange: (selection: EvidenceSelection) => void
}) {
  const loader = useCallback(
    (signal: AbortSignal) => selection.policy_id
      ? api.recoveryRuns(workspaceId, selection.policy_id, signal)
      : Promise.resolve([] as RecoveryRunSummary[]),
    [workspaceId, selection.policy_id],
  )

  const { data, loading, error } = useLoad(loader)

  const matchingRuns = data?.filter(
    (run) => run.dataset_id === node.dataset_id,
  ) ?? []

  const selectedRun = matchingRuns.find(
    (run) => run.id === selection.run_id,
  )

  return (
    <article className="graph-item evidence-picker">
      <div className="section-heading">
        <strong>{node.label}</strong>
        <ShieldCheck size={20} />
      </div>

      {!node.dataset_id ? (
        <p className="graph-help">
          No imported dataset is linked to this component.
          Its evidence-based availability remains unknown.
        </p>
      ) : (
        <>
          <label className="field-label">
            Verification policy
            <select
              value={selection.policy_id}
              onChange={(event) => onChange({
                policy_id: event.target.value,
                run_id: '',
              })}
            >
              <option value="">No evidence selected</option>
              {policies.map((policy) => (
                <option key={policy.id} value={policy.id}>
                  {policy.name}
                </option>
              ))}
            </select>
          </label>

          {error && <ErrorMessage error={error} />}

          {selection.policy_id && (
            <label className="field-label">
              Historical verification run
              <select
                value={selection.run_id}
                disabled={loading}
                onChange={(event) => onChange({
                  ...selection,
                  run_id: event.target.value,
                })}
              >
                <option value="">
                  {loading ? 'Loading runs...' : 'Select verification run'}
                </option>

                {matchingRuns.map((run) => (
                  <option key={run.id} value={run.id}>
                    {run.overall_status.toUpperCase()}
                    {' · '}
                    {formatDate(run.evaluated_at)}
                  </option>
                ))}
              </select>
            </label>
          )}

          {selection.policy_id && !loading &&
            !error && matchingRuns.length === 0 && (
              <p className="graph-help">
                No verification runs match this exact linked dataset.
                <Link
                  to={`/policies/${selection.policy_id}/runs/new`}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {' '}Run verification in a new tab.
                </Link>
              </p>
            )}

          {selectedRun && (
            <div className="section-heading">
              <Status value={selectedRun.overall_status} />

              <Link
                to={`/policies/${selection.policy_id}/runs/${selectedRun.id}`}
                target="_blank"
                rel="noopener noreferrer"
                className="back-link"
              >
                Inspect evidence
              </Link>
            </div>
          )}

          <p className="graph-help">
            The backend will evaluate the selected evidence and its
            freshness. Unselected evidence remains unknown.
          </p>
        </>
      )}
    </article>
  )
}
