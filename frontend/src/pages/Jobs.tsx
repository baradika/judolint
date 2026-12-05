import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, queryString } from '../api/client'
import type { ActionResponse, Job, Page } from '../api/types'
import {
  Badge,
  EmptyState,
  ErrorBanner,
  PageHeader,
  Panel,
  Pagination,
  ProgressBar,
  Skeleton,
} from '../components/ui'
import { useToast } from '../hooks/useToast'
import { useInitialLoad } from '../hooks/useInitialLoad'
import { usePolling } from '../hooks/usePolling'
import { JOB_STATE_META, TERMINAL_JOB_STATES, jobProgress } from '../lib/constants'
import { formatDateTime, formatNumber, shortId } from '../lib/format'

const STATE_OPTIONS = [
  '',
  'QUEUED',
  'RUNNING',
  'PAUSED',
  'COMPLETED',
  'FAILED',
  'CANCELLED',
  'INTERRUPTED',
]

const STAT_FIELDS = [
  { key: 'search_queries', label: 'Query' },
  { key: 'discovered_results', label: 'Hasil ditemukan' },
  { key: 'unique_candidates', label: 'Kandidat unik' },
  { key: 'scraped_pages', label: 'Halaman diambil' },
  { key: 'failed_urls', label: 'Gagal diambil' },
  { key: 'ai_classifications', label: 'Klasifikasi AI' },
  { key: 'cached_classifications', label: 'Dari cache' },
  { key: 'rule_classifications', label: 'Dari aturan' },
  { key: 'approved_candidates', label: 'Disetujui' },
]

function statNumber(stats: Record<string, unknown>, key: string): string {
  const value = stats[key]
  return typeof value === 'number' ? formatNumber(value) : '—'
}

export default function Jobs() {
  const [params] = useSearchParams()
  const focusedId = params.get('job')
  const { notify } = useToast()

  const [state, setState] = useState('')
  const [offset, setOffset] = useState(0)
  const [jobs, setJobs] = useState<Page<Job> | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [firstLoad, setFirstLoad] = useState(true)

  const load = useCallback(async () => {
    try {
      const page = await api<Page<Job>>(
        `/api/v1/jobs${queryString({ state: state || undefined, limit: 50, offset })}`,
      )
      setJobs(page)
      setError(null)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Daftar job tidak dapat dimuat')
    } finally {
      setFirstLoad(false)
    }
  }, [state, offset])

  useInitialLoad(load)

  const hasActiveJob = jobs?.items.some((job) => !TERMINAL_JOB_STATES.includes(job.state)) ?? false
  usePolling(() => void load(), hasActiveJob ? 1500 : null)

  useEffect(() => {
    if (!focusedId || !jobs) return
    document.getElementById(`job-${focusedId}`)?.scrollIntoView({ block: 'center' })
  }, [focusedId, jobs])

  async function runAction(job: Job, path: string, body?: unknown) {
    setBusyId(job.id)
    try {
      const response = await api<ActionResponse>(path, {
        method: 'POST',
        ...(body ? { body: JSON.stringify(body) } : {}),
      })
      notify(response.message || 'Aksi job berhasil', 'success')
      await load()
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : 'Aksi job gagal'
      setError(message)
      notify(message, 'error')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Eksekusi"
        title="Job discovery"
        description="Pantau progres job, jeda atau batalkan proses, dan ulangi job yang gagal."
      />

      {focusedId && (
        <div className="notice notice--info">
          <strong>Job baru dibuat</strong>
          <p>
            Job <code>{shortId(focusedId)}</code> masuk antrean. Progres akan diperbarui otomatis
            setiap 1,5 detik selama job berjalan.
          </p>
        </div>
      )}

      <Panel
        eyebrow="Daftar job"
        title="Riwayat proses"
        actions={
          <select
            className="input input--compact"
            value={state}
            onChange={(event) => {
              setState(event.target.value)
              setOffset(0)
            }}
            aria-label="Filter status job"
          >
            {STATE_OPTIONS.map((option) => (
              <option key={option} value={option}>
                {option ? (JOB_STATE_META[option]?.label ?? option) : 'Semua status'}
              </option>
            ))}
          </select>
        }
      >
        {firstLoad && <Skeleton lines={5} />}
        {!firstLoad && error && <ErrorBanner message={error} onRetry={() => void load()} />}
        {!firstLoad && !error && jobs?.items.length === 0 && (
          <EmptyState
            title="Belum ada job"
            description="Jalankan discovery dari halaman Discovery untuk membuat job pertama."
          />
        )}

        <div className="job-list">
          {jobs?.items.map((job) => {
            const meta = JOB_STATE_META[job.state] ?? { label: job.state, tone: 'neutral' as const }
            const stats = job.stats as Record<string, unknown>
            const providerErrors = Array.isArray(stats.provider_errors)
              ? (stats.provider_errors as { provider?: string; error?: string }[])
              : []
            const options = job.options as Record<string, unknown>
            const busy = busyId === job.id
            return (
              <article
                key={job.id}
                id={`job-${job.id}`}
                className={`job-card ${focusedId === job.id ? 'job-card--focused' : ''}`}
              >
                <header className="job-card-head">
                  <div>
                    <div className="job-card-title">
                      <code>{shortId(job.id)}</code>
                      <Badge tone={meta.tone} dot>{meta.label}</Badge>
                    </div>
                    <p>
                      {job.kind} · dibuat {formatDateTime(job.created_at)} ·{' '}
                      {(job.providers ?? []).join(', ') || 'tanpa penyedia'}
                    </p>
                  </div>
                  <div className="job-actions">
                    {(job.state === 'QUEUED' || job.state === 'RUNNING') && (
                      <>
                        <button
                          type="button"
                          className="btn btn--ghost btn--small"
                          disabled={busy}
                          onClick={() => void runAction(job, '/api/v1/discovery/pause', { job_id: job.id })}
                        >
                          Jeda
                        </button>
                        <button
                          type="button"
                          className="btn btn--ghost btn--small"
                          disabled={busy}
                          onClick={() => void runAction(job, '/api/v1/discovery/cancel', { job_id: job.id })}
                        >
                          Batalkan
                        </button>
                      </>
                    )}
                    {(job.state === 'PAUSED' || job.state === 'INTERRUPTED') && (
                      <>
                        <button
                          type="button"
                          className="btn btn--ghost btn--small"
                          disabled={busy}
                          onClick={() => void runAction(job, '/api/v1/discovery/resume', { job_id: job.id })}
                        >
                          Lanjutkan
                        </button>
                        {job.state === 'INTERRUPTED' && (
                          <button
                            type="button"
                            className="btn btn--ghost btn--small"
                            disabled={busy}
                            onClick={() => void runAction(job, '/api/v1/discovery/cancel', { job_id: job.id })}
                          >
                            Batalkan
                          </button>
                        )}
                      </>
                    )}
                    {['FAILED', 'CANCELLED', 'INTERRUPTED'].includes(job.state) && (
                      <button
                        type="button"
                        className="btn btn--primary btn--small"
                        disabled={busy}
                        onClick={() => void runAction(job, `/api/v1/jobs/${job.id}/retry`)}
                      >
                        Ulangi
                      </button>
                    )}
                  </div>
                </header>

                <ProgressBar
                  value={jobProgress(job)}
                  label={job.progress_message || 'Menunggu pembaruan'}
                  tone={
                    job.state === 'FAILED'
                      ? 'danger'
                      : job.state === 'CANCELLED'
                        ? 'warning'
                        : job.state === 'COMPLETED'
                          ? 'success'
                          : 'info'
                  }
                />

                <div className="stat-strip">
                  {STAT_FIELDS.map((field) => (
                    <div key={field.key}>
                      <span>{field.label}</span>
                      <strong>{statNumber(stats, field.key)}</strong>
                    </div>
                  ))}
                </div>

                <div className="chip-list">
                  <span className="chip-list-label">Opsi:</span>
                  <span className="chip chip--subtle">{String(options.query_limit ?? '—')} query</span>
                  <span className="chip chip--subtle">{String(options.max_results ?? '—')} hasil/query</span>
                  <span className="chip chip--subtle">scrape {options.scrape ? 'ya' : 'tidak'}</span>
                  <span className="chip chip--subtle">analisis {options.analyze ? 'ya' : 'tidak'}</span>
                  <span className="chip chip--subtle">render {options.render ? 'ya' : 'tidak'}</span>
                </div>

                {providerErrors.length > 0 && (
                  <div className="inline-notice">
                    <strong>Catatan penyedia</strong>
                    {providerErrors.map((item, index) => (
                      <p key={`${item.provider}-${index}`}>
                        {item.provider}: {item.error}
                      </p>
                    ))}
                  </div>
                )}

                {job.error && <div className="inline-notice inline-notice--danger">{job.error}</div>}

                <footer className="job-card-foot">
                  <span>Mulai: {formatDateTime(job.started_at)}</span>
                  <span>Selesai: {formatDateTime(job.finished_at)}</span>
                  <span>Diperbarui: {formatDateTime(job.updated_at)}</span>
                </footer>
              </article>
            )
          })}
        </div>

        {jobs && jobs.total > jobs.limit && (
          <Pagination
            total={jobs.total}
            limit={jobs.limit}
            offset={jobs.offset}
            onChange={setOffset}
          />
        )}
      </Panel>
    </>
  )
}
