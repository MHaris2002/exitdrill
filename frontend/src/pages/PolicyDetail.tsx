import { useCallback } from 'react'
import { useParams } from 'react-router'
import { AccessLink as Link } from '../access/AccessLink'
import { ArrowLeft, Play, ArrowRight } from 'lucide-react'
import { api } from '../api'
import { useLoad } from '../hooks/useLoad'
import { ErrorMessage, Empty, Status } from '../components/ui'
import PolicyRules from '../components/PolicyRules'
import { formatDate } from '../utils'

export default function PolicyDetail({
  workspaceId,
}: {
  workspaceId: string
}) {
  const { policyId = '' } = useParams()

  const loader = useCallback(
    async (signal: AbortSignal) => {
      const [policy, runs, datasets] = await Promise.all([
        api.recoveryPolicy(workspaceId, policyId, signal),
        api.recoveryRuns(workspaceId, policyId, signal),
        api.datasets(workspaceId, signal),
      ])

      return { policy, runs, datasets }
    },
    [workspaceId, policyId],
  )

  const { data, error, loading } = useLoad(loader)

  if (loading) return <p>Loading recovery policy...</p>
  if (error) return <ErrorMessage error={error} />
  if (!data) return null

  const { policy, runs, datasets } = data

  return (
    <>
      <Link to="/policies" className="back-link">
        <ArrowLeft size={17} /> Recovery policies
      </Link>

      <header className="page-header">
        <div>
          <h1>{policy.name}</h1>
          <p>Created {formatDate(policy.created_at)}</p>
        </div>

        <Link
          to={`/policies/${policyId}/runs/new`}
          className="button primary"
        >
          <Play size={18} /> Run verification
        </Link>
      </header>

      <section className="panel">
        <h2>Recovery requirements</h2>
        <PolicyRules config={policy.config} />
      </section>

      <section className="panel">
        <div className="section-heading">
          <h2>Verification history</h2>
          <span>{runs.length} recent runs</span>
        </div>

        {runs.length === 0 ? (
          <Empty>No verification runs recorded for this policy.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Dataset</th>
                  <th>Evaluated</th>
                  <th>Outcome</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((run) => (
                  <tr key={run.id}>
                    <td>
                      {datasets.find(
                        (dataset) => dataset.id === run.dataset_id,
                      )?.name ?? run.dataset_id}
                    </td>
                    <td>{formatDate(run.evaluated_at)}</td>
                    <td><Status value={run.overall_status} /></td>
                    <td>
                      <Link
                        className="button secondary"
                        to={`/policies/${policyId}/runs/${run.id}`}
                      >
                        View result <ArrowRight size={15} />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <p className="limitation">
        Verification checks supplied data against the configured rules.
        It does not independently demonstrate live operational recovery.
      </p>
    </>
  )
}
