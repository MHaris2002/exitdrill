import { useEffect, useState } from 'react'
import { api } from '../api'
import type { WorkspaceAccess } from '../api'
import { message } from '../utils'

interface AccessState {
  key: string
  access: WorkspaceAccess | null
  error: string
}

export function useWorkspaceAccess(
  workspaceId: string | undefined,
  revision: number,
) {

  const key = `${workspaceId ?? ''}:${revision}`

  const [state, setState] =
    useState<AccessState | null>(null)

  useEffect(() => {

    if (!workspaceId) return

    let disposed = false
    let controller: AbortController | null = null

    function refresh() {

      controller?.abort()

      const current = new AbortController()
      controller = current

      api.workspaceAccess(workspaceId!, current.signal)

        .then(access => {

          if (
            access.workspace_id !== workspaceId ||
            !Array.isArray(access.permissions) ||
            !access.permissions.includes('workspace:read')
          ) {
            throw new Error(
              'Invalid workspace access response.'
            )
          }

          if (!disposed && !current.signal.aborted) {
            setState({
              key,
              access,
              error: '',
            })
          }
        })

        .catch(error => {

          if (!disposed && !current.signal.aborted) {
            setState({
              key,
              access: null,
              error: message(error),
            })
          }

        })
    }

    refresh()

    const interval = window.setInterval(refresh, 30000)

    window.addEventListener('focus', refresh)

    return () => {
      disposed = true
      controller?.abort()
      window.clearInterval(interval)
      window.removeEventListener('focus', refresh)
    }

  }, [workspaceId, revision, key])

  return {
    access: state?.key === key
      ? state.access
      : null,

    error: state?.key === key
      ? state.error
      : '',
  }
}
