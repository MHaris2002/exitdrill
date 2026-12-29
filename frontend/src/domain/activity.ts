export const workspaceActionLabels: Record<string, string> = {
  'workspace.created': 'Workspace created',
  'dataset.imported': 'Dataset imported',
  'dataset.records_viewed': 'Dataset records viewed',
  'dependency_graph.created': 'Dependency map created',
  'simulation.executed': 'Disruption drill executed',
  'report.requested': 'Impact report requested',
  'recovery_policy.created': 'Recovery policy created',
  'recovery_verification.executed': 'Recovery verification executed',
  'evidence_simulation.executed': 'Evidence-linked drill executed',
  'recovery_package.generated': 'Recovery package generated',
  'member.added': 'Team member added',
  'member.role_changed': 'Member role changed',
  'member.removed': 'Team member removed',
}

export function workspaceActionLabel(
  action: string,
): string {
  return workspaceActionLabels[action] ?? action
}

export function securityActionLabel(
  action: string,
): string {
  switch (action) {
    case 'auth.login':
      return 'Account login'
    case 'auth.logout':
      return 'Account logout'
    default:
      return action
  }
}

export function formatActivityTime(
  value: string,
): string {
  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return 'Unknown time'
  }

  return new Intl.DateTimeFormat('en-GB', {
    dateStyle: 'medium',
    timeStyle: 'medium',
    timeZone: 'UTC',
  }).format(date) + ' UTC'
}

export function isAccountSecurityPath(
  pathname: string,
): boolean {
  return pathname
    .split(/[?#]/)[0]
    .replace(/\/+$/, '')
    .toLowerCase() === '/account/security'
}

export function activityRange(
  total: number,
  offset: number,
  count: number,
): string {
  if (count === 0) {
    return `0 events shown · ${total} matching`
  }

  return `${offset + 1}–${offset + count} of ${total} events`
}
