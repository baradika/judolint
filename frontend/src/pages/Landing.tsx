import { useCallback, useState } from 'react'
import { api } from '../api/client'
import type { SystemStatus } from '../api/types'
import { LandingNav, LandingPage } from '../components/landing'
import { ErrorBanner, Skeleton } from '../components/ui'
import { useInitialLoad } from '../hooks/useInitialLoad'

export default function Landing() {
  const [system, setSystem] = useState<SystemStatus | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    try {
      const status = await api<SystemStatus>('/api/v1/system/status')
      setSystem(status)
      setError(null)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Status backend tidak dapat dimuat')
    } finally {
      setLoading(false)
    }
  }, [])

  useInitialLoad(load)

  if (loading || error || !system) {
    return (
      <div className="lp-root">
        <LandingNav online={!error} />
        <div className="lp-loading">
          {error ? <ErrorBanner message={error} onRetry={() => void load()} /> : <Skeleton lines={6} />}
        </div>
      </div>
    )
  }

  return <LandingPage system={system} />
}
