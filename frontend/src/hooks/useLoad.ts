import { useEffect, useState } from 'react'
import { message } from '../utils'

type Loader<T> = (
  signal: AbortSignal
) => Promise<T>

interface LoadResult<T> {
  loader: Loader<T>
  data: T | null
  error: string
}

export function useLoad<T>(loader: Loader<T>) {

  const [result, setResult] =
    useState<LoadResult<T> | null>(null)

  useEffect(() => {

    const controller = new AbortController()

    loader(controller.signal)
      .then(data => {

        if (!controller.signal.aborted) {
          setResult({
            loader,
            data,
            error: '',
          })
        }

      })

      .catch(error => {

        if (!controller.signal.aborted) {
          setResult({
            loader,
            data: null,
            error: message(error),
          })
        }

      })

    return () => controller.abort()

  }, [loader])

  if (result?.loader !== loader) {
    return {
      data: null,
      error: '',
      loading: true,
    }
  }

  return {
    data: result.data,
    error: result.error,
    loading: false,
  }
}
