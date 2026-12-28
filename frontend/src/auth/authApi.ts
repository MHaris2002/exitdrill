export interface AuthUser {
  id: string
  email: string
  display_name: string
  is_active: boolean
}

function parseUser(value: unknown): AuthUser {
  if (
    typeof value !== 'object' ||
    value === null
  ) {
    throw new Error('Invalid authentication response.')
  }

  const user = value as Partial<AuthUser>

  if (
    typeof user.id !== 'string' ||
    typeof user.email !== 'string' ||
    typeof user.display_name !== 'string' ||
    user.is_active !== true
  ) {
    throw new Error('Invalid authentication response.')
  }

  return user as AuthUser
}

async function requestError(
  response: Response,
): Promise<Error> {
  const data = await response.json().catch(() => null)

  return new Error(
    typeof data?.detail === 'string'
      ? data.detail
      : `Authentication request failed (${response.status}).`
  )
}

export const authApi = {
  async login(
    email: string,
    password: string,
  ): Promise<AuthUser> {
    const response = await fetch('/api/v1/auth/login', {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'X-ExitDrill-Request': '1',
      },
      body: JSON.stringify({ email, password }),
    })

    if (!response.ok) {
      throw await requestError(response)
    }

    return parseUser(await response.json())
  },

  async me(
    signal?: AbortSignal,
  ): Promise<AuthUser | null> {
    const response = await fetch('/api/v1/auth/me', {
      credentials: 'same-origin',
      cache: 'no-store',
      signal,
    })

    if (response.status === 401) {
      return null
    }

    if (!response.ok) {
      throw await requestError(response)
    }

    return parseUser(await response.json())
  },

  async logout(): Promise<void> {
    const response = await fetch('/api/v1/auth/logout', {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'X-ExitDrill-Request': '1',
      },
    })

    if (!response.ok) {
      throw await requestError(response)
    }
  },
}
