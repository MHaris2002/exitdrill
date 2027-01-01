import type { PolicyConfig } from '../api'

export default function PolicyRules({
  config,
}: {
  config: PolicyConfig
}) {
  const rules = [
    ['Unique key columns', config.key_columns.join(', ')],
    ['Required columns', config.required_columns.join(', ')],
    ['Mandatory values', config.required_values.join(', ')],
    ['Minimum records', String(config.minimum_rows)],
    [
      'Maximum snapshot age',
      config.max_snapshot_age_minutes === null
        ? 'Not configured'
        : `${config.max_snapshot_age_minutes.toLocaleString()} minutes`,
    ],
    ['Cross-dataset rules', String(config.relationships.length)],
  ]

  return (
    <>
      <div className="policy-rule-grid">
        {rules.map(([label, value]) => (
          <div key={label} className="policy-rule-card">
            <span>{label}</span>
            <strong>{value || 'Not configured'}</strong>
          </div>
        ))}
      </div>

      {config.relationships.length > 0 && (
        <div className="graph-item-grid">
          {config.relationships.map((rule) => (
            <article key={rule.id} className="graph-item">
              <strong>{rule.id}</strong>
              <span>{rule.mode.replaceAll('_', ' ')}</span>
              <small>
                Candidate: {rule.local_columns.join(', ')}
              </small>
              <small>
                Reference columns: {rule.reference_columns.join(', ')}
              </small>
              <small>
                Reference dataset ID: {rule.reference_dataset_id}
              </small>
            </article>
          ))}
        </div>
      )}
    </>
  )
}
