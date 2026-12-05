import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, queryString } from '../api/client'
import type { Candidate, ClassificationLabel, Page, ReviewStatus } from '../api/types'
import {
  Badge,
  EmptyState,
  ErrorBanner,
  PageHeader,
  Panel,
  Pagination,
  Skeleton,
} from '../components/ui'
import { useInitialLoad } from '../hooks/useInitialLoad'
import {
  CLASSIFICATION_META,
  CLASSIFICATION_ORDER,
  REVIEW_META,
} from '../lib/constants'
import { formatDateTime, formatNumber, formatScore } from '../lib/format'

const REVIEW_OPTIONS: (ReviewStatus | '')[] = [
  'NEEDS_REVIEW',
  '',
  'APPROVED',
  'REJECTED',
  'INSUFFICIENT_EVIDENCE',
]

function classificationRank(value: ClassificationLabel | null | undefined): number {
  if (!value) return 6.5
  const index = CLASSIFICATION_ORDER.indexOf(value)
  return index === -1 ? 6.5 : index
}

function classificationBadge(value: ClassificationLabel | null | undefined) {
  if (!value) return <Badge tone="neutral">Belum dianalisis</Badge>
  const meta = CLASSIFICATION_META[value]
  return <Badge tone={meta.tone}>{meta.label}</Badge>
}

export default function Candidates() {
  const [reviewStatus, setReviewStatus] = useState<ReviewStatus | ''>('NEEDS_REVIEW')
  const [classification, setClassification] = useState('')
  const [host, setHost] = useState('')
  const [query, setQuery] = useState('')
  const [offset, setOffset] = useState(0)
  const [result, setResult] = useState<Page<Candidate> | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const page = await api<Page<Candidate>>(
        `/api/v1/candidates${queryString({
          review_status: reviewStatus || undefined,
          classification: classification || undefined,
          host: host || undefined,
          q: query || undefined,
          limit: 50,
          offset,
        })}`,
      )
      setResult(page)
      setError(null)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Daftar kandidat tidak dapat dimuat')
    } finally {
      setLoading(false)
    }
  }, [reviewStatus, classification, host, query, offset])

  useInitialLoad(load)

  const items = result
    ? [...result.items].sort((a, b) => {
        const rank = classificationRank(a.latest_classification) - classificationRank(b.latest_classification)
        if (rank !== 0) return rank
        return new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
      })
    : []

  return (
    <>
      <PageHeader
        eyebrow="Tinjauan"
        title="Kandidat"
        description="Periksa bukti dan tentukan status akhir setiap kandidat secara manual."
        actions={
          <Link className="btn btn--ghost" to="/export">
            Lihat ekspor
          </Link>
        }
      />

      <div className="notice notice--info notice--static">
        <strong>Urutan prioritas</strong>
        <p>
          Kandidat diurutkan dari label paling kuat. Belum dianalisis ditampilkan sebelum
          “Bukan judi”; kandidat bukan judi diturunkan prioritasnya.
        </p>
      </div>

      <Panel eyebrow="Filter" title="Saring kandidat">
        <div className="filter-grid">
          <label className="field">
            <span className="field-label">Status tinjauan</span>
            <select
              className="input"
              value={reviewStatus}
              onChange={(event) => {
                setReviewStatus(event.target.value as ReviewStatus | '')
                setOffset(0)
              }}
            >
              {REVIEW_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option ? REVIEW_META[option].label : 'Semua status'}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span className="field-label">Klasifikasi</span>
            <select
              className="input"
              value={classification}
              onChange={(event) => {
                setClassification(event.target.value)
                setOffset(0)
              }}
            >
              <option value="">Semua klasifikasi</option>
              {CLASSIFICATION_ORDER.map((option) => (
                <option key={option} value={option}>
                  {CLASSIFICATION_META[option].label}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span className="field-label">Host</span>
            <input
              className="input"
              value={host}
              onChange={(event) => {
                setHost(event.target.value)
                setOffset(0)
              }}
              placeholder="contoh.test"
            />
          </label>
          <label className="field">
            <span className="field-label">Cari URL</span>
            <input
              className="input"
              value={query}
              onChange={(event) => {
                setQuery(event.target.value)
                setOffset(0)
              }}
              placeholder="kata dalam URL"
            />
          </label>
        </div>
      </Panel>

      <Panel
        eyebrow="Hasil"
        title={`${formatNumber(result?.total ?? 0)} kandidat`}
        description="Skor keyakinan adalah heuristik, bukan probabilitas statistik."
      >
        {loading && <Skeleton lines={5} />}
        {!loading && error && <ErrorBanner message={error} onRetry={() => void load()} />}
        {!loading && !error && items.length === 0 && (
          <EmptyState
            title="Tidak ada kandidat"
            description="Ubah filter atau jalankan discovery untuk menambah kandidat baru."
          />
        )}

        <div className="candidate-list">
          {items.map((candidate) => (
            <article key={candidate.id} className="candidate-row">
              <div className="candidate-main">
                <div className="candidate-url-line">
                  <Link to={`/candidates/${candidate.id}`} className="candidate-url">
                    {candidate.normalized_url || candidate.original_url}
                  </Link>
                  <Badge tone={REVIEW_META[candidate.review_status].tone} dot>
                    {REVIEW_META[candidate.review_status].label}
                  </Badge>
                </div>
                <p className="candidate-path">{candidate.original_url}</p>
                <div className="chip-list chip-list--tight">
                  <span className="chip chip--subtle">{candidate.host}</span>
                  <span className="chip chip--subtle">{candidate.source_count} sumber</span>
                  <span className="chip chip--subtle">
                    Skor {formatScore(candidate.confidence_score)}
                  </span>
                  <span className="chip chip--subtle">
                    Diperbarui {formatDateTime(candidate.updated_at)}
                  </span>
                </div>
              </div>
              <div className="candidate-side">
                {classificationBadge(candidate.latest_classification)}
                <Link className="btn btn--ghost btn--small" to={`/candidates/${candidate.id}`}>
                  Periksa
                </Link>
              </div>
            </article>
          ))}
        </div>

        {result && result.total > result.limit && (
          <Pagination
            total={result.total}
            limit={result.limit}
            offset={result.offset}
            onChange={setOffset}
          />
        )}
      </Panel>
    </>
  )
}
