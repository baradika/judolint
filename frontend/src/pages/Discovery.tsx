import { useCallback, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import type {
  AIStatus,
  DiscoveryPreviewResponse,
  Job,
  SystemStatus,
} from '../api/types'
import {
  Badge,
  ErrorBanner,
  Field,
  PageHeader,
  Panel,
  Skeleton,
  Toggle,
} from '../components/ui'
import { useToast } from '../hooks/useToast'
import { useInitialLoad } from '../hooks/useInitialLoad'
import { DISCOVERY_CATEGORIES } from '../lib/constants'

function splitTerms(value: string): string[] {
  return value
    .split(/[,\n]/)
    .map((term) => term.trim())
    .filter(Boolean)
}

function optionalNumber(value: string): number | null {
  const parsed = Number(value)
  return Number.isFinite(parsed) && parsed > 0 ? parsed : null
}

export default function Discovery() {
  const navigate = useNavigate()
  const { notify } = useToast()

  const [system, setSystem] = useState<SystemStatus | null>(null)
  const [ai, setAi] = useState<AIStatus | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  const [providers, setProviders] = useState<string[]>([])
  const [categories, setCategories] = useState<string[]>(
    DISCOVERY_CATEGORIES.map((category) => category.value),
  )
  const [extraTerms, setExtraTerms] = useState('')
  const [queryLimit, setQueryLimit] = useState(10)
  const [maxResults, setMaxResults] = useState(10)
  const [scrape, setScrape] = useState(true)
  const [analyze, setAnalyze] = useState(true)
  const [render, setRender] = useState(false)
  const [maxPages, setMaxPages] = useState('5')
  const [maxDepth, setMaxDepth] = useState('1')

  const [preview, setPreview] = useState<DiscoveryPreviewResponse | null>(null)
  const [busy, setBusy] = useState<'preview' | 'start' | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      const [status, aiStatus] = await Promise.all([
        api<SystemStatus>('/api/v1/system/status'),
        api<AIStatus>('/api/v1/ai/status'),
      ])
      setSystem(status)
      setAi(aiStatus)
      const searchProviders = status.providers
        .filter((provider) => provider.available && provider.provider_type !== 'renderer')
        .map((provider) => provider.name)
      setProviders(searchProviders)
      setRender(Boolean(status.providers.find((provider) => provider.name === 'obscura')?.available))
      setLoadError(null)
    } catch (cause) {
      setLoadError(cause instanceof Error ? cause.message : 'Status tidak dapat dimuat')
    }
  }, [])

  useInitialLoad(load)

  const searchProviders = (system?.providers ?? []).filter(
    (provider) => provider.provider_type !== 'renderer',
  )
  const rendererAvailable = Boolean(
    system?.providers.find((provider) => provider.name === 'obscura')?.available,
  )

  function toggleCategory(value: string) {
    setCategories((current) =>
      current.includes(value) ? current.filter((item) => item !== value) : [...current, value],
    )
  }

  function toggleProvider(name: string) {
    setProviders((current) =>
      current.includes(name) ? current.filter((item) => item !== name) : [...current, name],
    )
  }

  async function handlePreview() {
    setBusy('preview')
    setActionError(null)
    try {
      const result = await api<DiscoveryPreviewResponse>('/api/v1/discovery/preview', {
        method: 'POST',
        body: JSON.stringify({
          categories,
          extra_terms: splitTerms(extraTerms),
          max_queries: queryLimit,
        }),
      })
      setPreview(result)
    } catch (cause) {
      setActionError(cause instanceof Error ? cause.message : 'Pratinjau gagal')
    } finally {
      setBusy(null)
    }
  }

  async function handleStart() {
    setBusy('start')
    setActionError(null)
    try {
      const job = await api<Job>('/api/v1/discovery/start', {
        method: 'POST',
        body: JSON.stringify({
          providers,
          categories,
          extra_terms: splitTerms(extraTerms),
          query_limit: queryLimit,
          max_results: maxResults,
          scrape,
          analyze,
          render: rendererAvailable && render,
          max_pages_per_domain: optionalNumber(maxPages),
          max_crawl_depth: optionalNumber(maxDepth),
        }),
      })
      notify(`Job ${job.id.slice(0, 8)} dibuat dan masuk antrean`, 'success')
      navigate(`/jobs?job=${job.id}`)
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : 'Discovery gagal dimulai'
      setActionError(message)
      notify(message, 'error')
    } finally {
      setBusy(null)
    }
  }

  if (loadError) {
    return (
      <>
        <PageHeader
          eyebrow="Discovery"
          title="Mulai discovery"
          description="Bentuk query, pilih penyedia, lalu jalankan pencarian kandidat."
        />
        <ErrorBanner message={loadError} onRetry={() => void load()} />
      </>
    )
  }

  return (
    <>
      <PageHeader
        eyebrow="Discovery"
        title="Mulai discovery"
        description="Susun query deterministik, lalu jalankan job pencarian dan analisis."
      />

      {ai?.paused && (
        <div className="notice notice--warning">
          <strong>AI sedang dijeda</strong>
          <p>
            {ai.pause_reason ?? 'Allowance tidak tersedia'}. Job tetap bisa dijalankan;
            klasifikasi akan memakai aturan deterministik.
          </p>
        </div>
      )}

      {!system && <Panel><Skeleton lines={5} /></Panel>}

      {system && (
        <>
          <Panel
            eyebrow="Langkah 1"
            title="Sumber & kata kunci"
            description="Penyedia yang tidak tersedia tidak dapat dipilih."
          >
            <div className="form-grid">
              <div className="form-block">
                <span className="form-block-title">Penyedia discovery</span>
                <div className="check-grid">
                  {searchProviders.map((provider) => (
                    <label
                      key={provider.name}
                      className={`check-option ${provider.available ? '' : 'check-option--disabled'}`}
                    >
                      <input
                        type="checkbox"
                        disabled={!provider.available}
                        checked={providers.includes(provider.name)}
                        onChange={() => toggleProvider(provider.name)}
                      />
                      <span>
                        <strong>{provider.name}</strong>
                        <small>{provider.provider_type}</small>
                      </span>
                      <Badge tone={provider.available ? 'success' : 'neutral'} dot>
                        {provider.available ? 'Tersedia' : 'Tidak tersedia'}
                      </Badge>
                    </label>
                  ))}
                </div>
                {providers.length === 0 && (
                  <p className="field-hint">
                    Belum ada penyedia aktif. Isi kredensial penyedia di backend untuk
                    menjalankan discovery nyata.
                  </p>
                )}
              </div>

              <div className="form-block">
                <span className="form-block-title">Kategori query</span>
                <div className="check-grid">
                  {DISCOVERY_CATEGORIES.map((category) => (
                    <label key={category.value} className="check-option">
                      <input
                        type="checkbox"
                        checked={categories.includes(category.value)}
                        onChange={() => toggleCategory(category.value)}
                      />
                      <span>
                        <strong>{category.label}</strong>
                        <small>{category.hint}</small>
                      </span>
                    </label>
                  ))}
                </div>
              </div>
            </div>

            <Field
              label="Istilah tambahan"
              hint="Pisahkan dengan koma atau baris baru. Query buatan sendiri mendapat prioritas tertinggi."
            >
              <input
                className="input"
                value={extraTerms}
                onChange={(event) => setExtraTerms(event.target.value)}
                placeholder="misal: daftar slot terpercaya, link alternatif judi"
              />
            </Field>
          </Panel>

          <Panel
            eyebrow="Langkah 2"
            title="Batas & pemrosesan"
            description="Job dengan analisis AI dapat berjalan lama karena batas rate model free."
          >
            <div className="form-grid form-grid--three">
              <Field label="Jumlah query" hint="1–200">
                <input
                  className="input"
                  type="number"
                  min={1}
                  max={200}
                  value={queryLimit}
                  onChange={(event) => setQueryLimit(Number(event.target.value))}
                />
              </Field>
              <Field label="Hasil per query" hint="1–50">
                <input
                  className="input"
                  type="number"
                  min={1}
                  max={50}
                  value={maxResults}
                  onChange={(event) => setMaxResults(Number(event.target.value))}
                />
              </Field>
              <Field label="Maks. halaman per domain" hint="Kosongkan untuk default server">
                <input
                  className="input"
                  type="number"
                  min={1}
                  max={50}
                  value={maxPages}
                  onChange={(event) => setMaxPages(event.target.value)}
                />
              </Field>
              <Field label="Kedalaman crawling" hint="0–5">
                <input
                  className="input"
                  type="number"
                  min={0}
                  max={5}
                  value={maxDepth}
                  onChange={(event) => setMaxDepth(event.target.value)}
                />
              </Field>
            </div>

            <div className="toggle-grid">
              <Toggle label="Scraping" description="Ambil konten halaman kandidat" checked={scrape} onChange={setScrape} />
              <Toggle
                label="Analisis"
                description="Klasifikasi memakai aturan dan AI bila tersedia"
                checked={analyze}
                onChange={setAnalyze}
              />
              <Toggle
                label="Rendering JavaScript"
                description={rendererAvailable ? 'Memerlukan Obscura aktif' : 'Obscura tidak tersedia'}
                checked={render && rendererAvailable}
                onChange={setRender}
                disabled={!rendererAvailable}
              />
            </div>
          </Panel>

          <Panel
            eyebrow="Langkah 3"
            title="Pratinjau query"
            description="Periksa query yang akan dijalankan sebelum membuat job."
            actions={
              <button
                type="button"
                className="btn btn--ghost"
                disabled={busy !== null || categories.length === 0}
                onClick={() => void handlePreview()}
              >
                {busy === 'preview' ? 'Memuat…' : 'Lihat pratinjau'}
              </button>
            }
          >
            {preview ? (
              <>
                <p className="result-summary">
                  <strong>{preview.count}</strong> query dihasilkan dari pengaturan ini.
                </p>
                <div className="query-list">
                  {preview.queries.map((query) => (
                    <div key={query.text} className="query-row">
                      <code>{query.text}</code>
                      <div>
                        <Badge tone="neutral">{query.category}</Badge>
                        <span className="query-priority">prioritas {query.priority}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <p className="muted">Belum ada pratinjau. Klik “Lihat pratinjau” untuk memeriksa query.</p>
            )}
          </Panel>

          {actionError && <ErrorBanner message={actionError} />}

          <div className="action-bar">
            <div>
              <strong>Siap menjalankan discovery</strong>
              <p>Job dibuat dalam antrean dan diproses satu per satu oleh worker.</p>
            </div>
            <button
              type="button"
              className="btn btn--primary btn--large"
              disabled={busy !== null || providers.length === 0}
              onClick={() => void handleStart()}
            >
              {busy === 'start' ? 'Membuat job…' : 'Mulai discovery'}
            </button>
          </div>
        </>
      )}
    </>
  )
}
