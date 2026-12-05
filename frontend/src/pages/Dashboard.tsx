import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import type { AIStatus, SystemStatus } from '../api/types'
import {
  Badge,
  ErrorBanner,
  PageHeader,
  Panel,
  ProgressBar,
  Skeleton,
  StatCard,
} from '../components/ui'
import { useInitialLoad } from '../hooks/useInitialLoad'
import { usePolling } from '../hooks/usePolling'
import { formatDateTime, formatNumber } from '../lib/format'

export default function Dashboard() {
  const [system, setSystem] = useState<SystemStatus | null>(null)
  const [ai, setAi] = useState<AIStatus | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    try {
      const [status, aiStatus] = await Promise.all([
        api<SystemStatus>('/api/v1/system/status'),
        api<AIStatus>('/api/v1/ai/status'),
      ])
      setSystem(status)
      setAi(aiStatus)
      setError(null)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Status tidak dapat dimuat')
    } finally {
      setLoading(false)
    }
  }, [])

  useInitialLoad(load)

  usePolling(() => void load(), 5000)

  if (loading) {
    return (
      <>
        <PageHeader
          eyebrow="Ikhtisar"
          title="Ringkasan sistem"
          description="Memuat status backend, penyedia, dan kondisi AI."
        />
        <Panel>
          <Skeleton lines={5} />
        </Panel>
      </>
    )
  }

  if (error || !system || !ai) {
    return (
      <>
        <PageHeader
          eyebrow="Ikhtisar"
          title="Ringkasan sistem"
          description="Status backend JUDOLINT dan kesiapan klasifikasi."
        />
        <ErrorBanner message={error ?? 'Data status tidak tersedia'} onRetry={() => void load()} />
      </>
    )
  }

  const counts = system.counts
  const usage = ai.usage

  return (
    <>
      <PageHeader
        eyebrow="Ikhtisar"
        title="Ringkasan sistem"
        description="Pantau kesehatan backend, hasil kerja, dan kesiapan klasifikasi AI."
        actions={
          <>
            <Link className="btn btn--ghost" to="/candidates">
              Lihat kandidat
            </Link>
            <Link className="btn btn--primary" to="/discovery">
              Mulai discovery
            </Link>
          </>
        }
      />

      <div className="stat-grid">
        <StatCard
          label="Seluruh kandidat"
          value={formatNumber(counts.candidates)}
          hint="URL unik yang tersimpan"
        />
        <StatCard
          label="Perlu ditinjau"
          value={formatNumber(counts.candidates_needs_review)}
          hint="Menunggu keputusan operator"
          tone="info"
        />
        <StatCard
          label="Disetujui"
          value={formatNumber(counts.candidates_approved)}
          hint="Masuk daftar ekspor"
          tone="success"
        />
        <StatCard
          label="Job berjalan"
          value={formatNumber(counts.jobs_running)}
          hint={`${formatNumber(counts.jobs_queued)} dalam antrean`}
          tone={counts.jobs_running > 0 ? 'warning' : 'neutral'}
        />
      </div>

      <div className="grid-2">
        <Panel
          eyebrow="Layanan"
          title="Status aplikasi"
          description="Informasi runtime dari endpoint status sistem."
        >
          <dl className="detail-grid">
            <div>
              <dt>Status aplikasi</dt>
              <dd>
                <Badge tone="success" dot>
                  Aktif
                </Badge>
              </dd>
            </div>
            <div>
              <dt>Versi</dt>
              <dd>{system.version}</dd>
            </div>
            <div>
              <dt>Lingkungan</dt>
              <dd>{system.app_env}</dd>
            </div>
            <div>
              <dt>Database</dt>
              <dd>{system.database}</dd>
            </div>
            <div>
              <dt>Worker</dt>
              <dd>
                <Badge tone={system.worker_running ? 'success' : 'warning'} dot>
                  {system.worker_running ? 'Berjalan' : 'Tidak berjalan'}
                </Badge>
              </dd>
            </div>
            <div>
              <dt>Klasifikasi tersimpan</dt>
              <dd>{formatNumber(counts.classifications)}</dd>
            </div>
            <div>
              <dt>Bukti tersimpan</dt>
              <dd>{formatNumber(counts.evidence)}</dd>
            </div>
            <div>
              <dt>Total job</dt>
              <dd>{formatNumber(counts.jobs)}</dd>
            </div>
          </dl>
        </Panel>

        <Panel
          eyebrow="Penyedia"
          title="Sumber discovery & rendering"
          description="Penyedia tidak tersedia adalah kondisi normal, bukan kegagalan sistem."
        >
          <div className="provider-list">
            {system.providers.map((provider) => (
              <div key={provider.name} className="provider-row">
                <div>
                  <strong>{provider.name}</strong>
                  <span className="provider-type">{provider.provider_type}</span>
                </div>
                <div className="provider-status">
                  <Badge tone={provider.available ? 'success' : 'neutral'} dot>
                    {provider.available ? 'Tersedia' : 'Tidak tersedia'}
                  </Badge>
                  {provider.detail && <p>{provider.detail}</p>}
                </div>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      <Panel
        eyebrow="Klasifikasi"
        title="Status AI"
        description="Model free dipilih otomatis dari allowance Token Harbor."
        actions={
          <Badge tone={ai.paused ? 'warning' : 'success'} dot>
            {ai.paused ? 'Dijeda' : 'Aktif'}
          </Badge>
        }
      >
        {ai.paused && (
          <div className="notice notice--warning">
            <strong>Klasifikasi AI sedang dijeda</strong>
            <p>
              {ai.pause_reason ?? 'Allowance tidak tersedia'}. Discovery dan scraping tetap
              berjalan memakai aturan deterministik.
            </p>
          </div>
        )}

        <dl className="detail-grid">
          <div>
            <dt>Model terpilih</dt>
            <dd>{ai.selected_model ?? 'Belum ada model'}</dd>
          </div>
          <div>
            <dt>Sumber model</dt>
            <dd>{ai.model_source}</dd>
          </div>
          <div>
            <dt>Allowance</dt>
            <dd>
              <Badge tone={ai.allowance_available ? 'success' : 'warning'} dot>
                {ai.allowance_available ? 'Tersedia' : 'Tidak tersedia'}
              </Badge>
            </dd>
          </div>
          <div>
            <dt>Ditetakkan ulang</dt>
            <dd>{formatDateTime(ai.reset_at)}</dd>
          </div>
        </dl>

        {ai.used_pct !== null && (
          <div className="ai-usage-bar">
            <ProgressBar value={ai.used_pct} label="Pemakaian allowance" tone="info" />
          </div>
        )}

        <div className="chip-list">
          <span className="chip-list-label">Model free:</span>
          {ai.free_models.length ? (
            ai.free_models.map((model) => (
              <span key={model} className="chip chip--subtle">
                {model}
              </span>
            ))
          ) : (
            <span className="muted">Tidak ada daftar model free saat ini.</span>
          )}
        </div>

        <div className="metric-grid">
          <div>
            <span>Permintaan dikirim</span>
            <strong>{formatNumber(usage.requests_sent)}</strong>
          </div>
          <div>
            <span>Cache hit</span>
            <strong>{formatNumber(usage.cache_hits)}</strong>
          </div>
          <div>
            <span>Cache miss</span>
            <strong>{formatNumber(usage.cache_misses)}</strong>
          </div>
          <div>
            <span>Permintaan gagal</span>
            <strong>{formatNumber(usage.failures)}</strong>
          </div>
          <div>
            <span>Token input</span>
            <strong>{formatNumber(usage.input_tokens)}</strong>
          </div>
          <div>
            <span>Token output</span>
            <strong>{formatNumber(usage.output_tokens)}</strong>
          </div>
        </div>
      </Panel>

      <div className="notice notice--info notice--static">
        <strong>Cara membaca hasil</strong>
        <p>
          Skor keyakinan adalah heuristik, bukan probabilitas statistik. Setiap klasifikasi
          memerlukan tinjauan manusia; AI tidak pernah menyetujui kandidat untuk submit.
        </p>
      </div>
    </>
  )
}
