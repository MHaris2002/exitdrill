import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { ShieldAlert } from 'lucide-react'

import type { Permission } from '../api'
import { useAccess } from './AccessContext'
import { hasPermission } from './accessPolicy'

interface Props {
  permission: Permission
  children: ReactNode
}

export function AccessDenied() {
  return (
    <section className="panel access-denied">

      <div className="access-denied-icon">
        <ShieldAlert size={32} />
      </div>

      <h1>Access restricted</h1>

      <p>
        Your current workspace role does not permit
        this operation.
      </p>

      <p>
        Contact your workspace owner if you need
        additional permissions.
      </p>

      <Link className="button primary" to="/">
        Return to overview
      </Link>

    </section>
  )
}

export function RequirePermission({
  permission,
  children,
}: Props) {

  const access = useAccess()

  if (!hasPermission(access, permission)) {
    return <AccessDenied />
  }

  return <>{children}</>
}

export function PermissionGate({
  permission,
  children,
}: Props) {

  const access = useAccess()

  return hasPermission(access, permission)
    ? <>{children}</>
    : null
}
