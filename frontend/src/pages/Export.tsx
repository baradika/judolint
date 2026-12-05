import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, apiUrl } from '../api/client'
import type { ExportHistoryItem, ExportResponse, SystemStatus } from '../api/types'
import { useToast } from '../hooks/useToast'
import { useInitialLoad } from '../hooks/useInitialLoad'
import {
  Badge,
  ErrorBanner,
  PageHeader,
  Panel,
  Skeleton,
} from '../components/ui'
import { basename, formatDateTime, formatNumber } from '../lib/format'

export default function Export() {
  const { notify } = useToast()

  const [system, setSystem] = useState<SystemStatus | null>(null)
  const [history, setHistory] = useState<ExportHistoryItem[]>([])
  const [result, setResult] = useState<ExportResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      const [status, rows] = await Promise.all([
        api<SystemStatus>('/api/v1/system/status'),
        api<ExportHistoryItem[]>('/api/v1/exports/history?limit=20'),
      ])
      setSystem(status)
      setHistory(rows)
      setError(null)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Data ekspor tidak dapat dimuat')
    } finally {
      setLoading(false)
    }
  }, [])

  useInitialLoad(load)

  async function handleGenerate() {
    setBusy(true)
    setError(null)
    try {
      const response = await api<ExportResponse>('/api/v1/exports/generate', { method: 'POST' })
      setResult(response)
      notify(`Ekspor dibuat: ${response.ready_count} URL siap submit`, 'success')
      await load()
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : 'Ekspor gagal dibuat'
      setError(message)
      notify(message, 'error')
    } finally {
      setBusy(false)
    }
  }

  const counts = system?.counts
  const approved = counts?.candidates_approved ?? 0
  const notReady = Math.max(0, (counts?.candidates ?? 0) - approved)

  return (
    <>
      <PageHeader
        eyebrow="Penyerahan"
        title="Ekspor daftar submit"
        description="Hasilkan berkas berisi hanya kandidat yang disetujui operator."
        actions={
          <Link className="btn btn--ghost" to="/candidates">
            Tinjau kandidat
          </Link>
        }
      />

      {loading && <Panel><Skeleton lines={5} /></Panel>}
      {!loading && error && <ErrorBanner message={error} onRetry={() => void load()} />}

      {!loading && system && (
        <>
          <div className="stat-grid">
            <div className="stat-card stat-card--success">
              <span className="stat-card-label">Siap submit</span>
              <strong className="stat-card-value">{formatNumber(approved)}</strong>
              <span className="stat-card-hint">Berkas ekspor hanya memuat ini</span>
            </div>
            <div className="stat-card stat-card--warning">
              <span className="stat-card-label">Belum siap</span>
              <strong className="stat-card-value">{formatNumber(notReady)}</strong>
              <span className="stat-card-hint">
                {formatNumber(counts?.candidates_needs_review ?? 0)} masih perlu ditinjau
              </span>
            </div>
            <div className="stat-card">
              <span className="stat-card-label">Ditolak</span>
              <strong className="stat-card-value">{formatNumber(counts?.candidates_rejected ?? 0)}</strong>
              <span className="stat-card-hint">Tidak masuk daftar submit</span>
            </div>
          </div>

          {approved === 0 && (
            <div className="notice notice--warning">
              <strong>Belum ada kandidat yang disetujui</strong>
              <p>
                Menjalankan ekspor sekarang akan menghasilkan berkas kosong. Setujui kandidat
                terlebih dahulu dari halaman Kandidat.
              </p>
            </div>
          )}

          <Panel
            eyebrow="Berkas"
            title="Buat dan unduh ekspor"
            description="Berkas dibuat ulang oleh backend setiap permintaan unduh."
            actions={
              <button
                type="button"
                className="btn btn--primary"
                disabled={busy}
                onClick={() => void handleGenerate()}
              >
                {busy ? 'Membuat…' : 'Buat ulang ekspor'}
              </button>
            }
          >
            {result ? (
              <dl className="detail-grid">
                <div>
                  <dt>Jumlah siap submit</dt>
                  <dd><Badge tone="success" dot>{result.ready_count} URL</Badge></dd>
                </div>
                <div>
                  <dt>Dibuat</dt>
                  <dd>{formatDateTime(result.generated_at)}</dd>
                </div>
                <div>
                  <dt>ID riwayat</dt>
                  <dd>{result.history_id ?? '—'}</dd>
                </div>
              </dl>
            ) : (
              <p className="muted">Belum ada ekspor yang dibuat pada sesi ini.</p>
            )}

            <div className="download-row">
              <button
                type="button"
                className="btn btn--ghost"
                onClick={() => window.open(apiUrl('/api/v1/exports/submission-ready?fmt=txt'), '_blank')}
              >
                Unduh TXT
              </button>
              <button
                type="button"
                className="btn btn--ghost"
                onClick={() => window.open(apiUrl('/api/v1/exports/submission-ready?fmt=csv'), '_blank')}
              >
                Unduh CSV
              </button>
            </div>

            {result && (
              <div className="chip-list">
                <span className="chip-list-label">Berkas dihasilkan:</span>
                {Object.values(result.files).map((path) => (
                  <span key={path} className="chip chip--subtle">{basename(path)}</span>
                ))}
              </div>
            )}
          </Panel>

          <div className="grid-2">
            <Panel eyebrow="Aturan" title="Format URL kompetisi">
              <ul className="rule-list">
                <li>Memakai skema http atau https.</li>
                <li>Tanpa port eksplisit.</li>
                <li>Bukan alamat IP dan bukan localhost.</li>
                <li>Panjang maksimal 300 karakter.</li>
              </ul>
              <div className="inline-notice">
                Pemeriksaan duplikat global dilakukan di dashboard IMPHNEN, bukan di backend ini.
                Tidak ada pengiriman otomatis ke dashboard.
              </div>
            </Panel>

            <Panel eyebrow="Riwayat" title="Ekspor sebelumnya">
              {history.length === 0 ? (
                <p className="muted">Belum ada riwayat ekspor.</p>
              ) : (
                <div className="history-list">
                  {history.map((item) => (
                    <article key={item.id} className="history-item">
                      <header>
                        <Badge tone="neutral">{item.kind}</Badge>
                        <span>{formatNumber(item.count)} entri</span>
                        <span className="muted">{formatDateTime(item.created_at)}</span>
                      </header>
                      <p className="break-text">{basename(item.path)}</p>
                    </article>
                  ))}
                </div>
              )}
            </Panel>
          </div>
        </>
      )}
    </>
  )
}
