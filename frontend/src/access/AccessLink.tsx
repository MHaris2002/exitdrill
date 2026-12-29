import type { ComponentProps } from 'react'
import { Link, useResolvedPath } from 'react-router'

import { useAccess } from './AccessContext'
import {
  hasPermission,
  permissionForPath,
} from './accessPolicy'

type Props = ComponentProps<typeof Link>

export function AccessLink(props: Props) {

  const access = useAccess()

  const resolved = useResolvedPath(props.to, {
    relative: props.relative,
  })

  const required = permissionForPath(
    resolved.pathname
  )

  if (!hasPermission(access, required)) {
    return (
      <span
        className={`${props.className ?? ''} access-disabled`}
        aria-disabled="true"
        title="Your workspace role does not permit this action."
      >
        {props.children}
      </span>
    )
  }

  return <Link {...props} />
}
