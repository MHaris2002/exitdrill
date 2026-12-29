import { createContext, useContext } from 'react'
import type { WorkspaceAccess } from '../api'

export const AccessContext =
  createContext<WorkspaceAccess | null>(null)

export function useAccess() {
  return useContext(AccessContext)
}
