import type {
  Permission,
  WorkspaceAccess,
  WorkspaceRole,
} from '../api'

export const roleLabels: Record<WorkspaceRole, string> = {
  owner: 'Owner',
  administrator: 'Administrator',
  analyst: 'Analyst',
  viewer: 'Viewer',
}

export const roleDescriptions = {
  owner: 'Full workspace access and team management.',
  administrator: 'Manage configuration, execute drills and export recovery packages.',
  analyst: 'Inspect records, execute drills and download impact reports.',
  viewer: 'Read workspace metadata and historical results.',
}

export function hasPermission(
  access: WorkspaceAccess | null,
  permission: Permission,
): boolean {
  return access?.permissions.includes(permission) === true
}

export function permissionForPath(
  pathname: string,
): Permission {

  if (
    /^\/drills\/[^/]+\/[^/]+\/ai-analysis\/?$/i.test(
      pathname.split(/[?#]/, 1)[0] ?? ''
    )
  ) {
    return 'ai:analyze'
  }


  const path = pathname
    .split(/[?#]/)[0]
    .replace(/\/+$/, '')
    .toLowerCase()

  if (
    path === '/activity' ||
    /^\/api\/v1\/workspaces\/[^/]+\/audit-events$/.test(path)
  ) {
    return 'audit:read'
  }

  if (path === '/team') {
    return 'members:manage'
  }

  if (
    path === '/datasets/new' ||
    path === '/dependencies/new' ||
    path === '/policies/new' ||
    /^\/dependencies\/[^/]+\/revise$/.test(path)
  ) {
    return 'configuration:write'
  }

  if (
    path === '/drills/new' ||
    /^\/policies\/[^/]+\/runs\/new$/.test(path)
  ) {
    return 'drill:execute'
  }

  if (
    path === '/drills/packages' ||
    /^\/drills\/[^/]+\/[^/]+\/package$/.test(path)
  ) {
    return 'package:export'
  }

  if (
    /^\/api\/v1\/workspaces\/[^/]+\/dependency-graphs\/[^/]+\/simulations\/[^/]+\/report\/download$/.test(path)
  ) {
    return 'report:download'
  }

  return 'workspace:read'
}
