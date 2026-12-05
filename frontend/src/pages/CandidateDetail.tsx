import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, apiUrl } from '../api/client'
import type { CandidateDetail, ReviewStatus } from '../api/types'
import {
  Badge,
  ErrorBanner,
  PageHeader,
  Panel,
  Skeleton,
} from '../components/ui'
import { useToast } from '../hooks/useToast'
import { useInitialLoad } from '../hooks/useInitialLoad'
import {
  CLASSIFICATION_META,
  CLASSIFICATION_SOURCE_LABEL,
  EVIDENCE_KIND_LABEL,
  REVIEW_DECISIONS,
  REVIEW_META,
} from '../lib/constants'
import { formatDateTime, formatScore } from '../lib/format'

function stringList(values: unknown[] | undefined): string[] {
  return (values ?? []).filter((value): value is string => typeof value === 'string')
}

export default function CandidateDetail() {
  const { id } = useParams()
  const { notify } = useToast()

  const [detail, setDetail] = useState<CandidateDetail | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  const [decision, setDecision] = useState<ReviewStatus>('APPROVED')
  const [reviewer, setReviewer] = useState('operator')
  const [notes, setNotes] = useState('')
  const [force, setForce] = useState(true)
  const [busy, setBusy] = useState<'analyze' | 'review' | null>(null)
  const [formError, setFormError] = useState<string | null>(null)

  const load = useCallback(async () => {
    if (!id) return
    setLoading(true)
    try {
      const result = await api<CandidateDetail>(`/api/v1/candidates/${id}`)
      setDetail(result)
      setError(null)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Detail kandidat tidak dapat dimuat')
    } finally {
      setLoading(false)
    }
  }, [id])

  useInitialLoad(load)

  async function handleAnalyze() {
    if (!id) return
    setBusy('analyze')
    setFormError(null)
    try {
      await api(`/api/v1/candidates/${id}/analyze`, {
        method: 'POST',
        body: JSON.stringify({ force }),
      })
      notify('Analisis selesai', 'success')
      await load()
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : 'Analisis gagal'
      setFormError(message)
      notify(message, 'error')
    } finally {
      setBusy(null)
    }
  }

  async function handleReview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!id) return
    if (!notes.trim()) {
      setFormError('Catatan wajib diisi agar keputusan dapat diaudit.')
      return
    }
    setBusy('review')
    setFormError(null)
    try {
      await api(`/api/v1/candidates/${id}/review`, {
        method: 'POST',
        body: JSON.stringify({
          decision,
          reviewer: reviewer.trim() || 'operator',
          notes: notes.trim(),
        }),
      })
      notify(`Kandidat ditandai ${REVIEW_META[decision].label}`, 'success')
      setNotes('')
      await load()
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : 'Review gagal disimpan'
      setFormError(message)
      notify(message, 'error')
    } finally {
      setBusy(null)
    }
  }

  if (loading) {
    return (
      <>
        <PageHeader eyebrow="Tinjauan" title="Detail kandidat" description="Memuat bukti dan riwayat klasifikasi." />
        <Panel><Skeleton lines={6} /></Panel>
      </>
    )
  }

  if (error || !detail) {
    return (
      <>
        <PageHeader eyebrow="Tinjauan" title="Detail kandidat" description="Bukti dan riwayat keputusan kandidat." />
        <ErrorBanner message={error ?? 'Kandidat tidak ditemukan'} onRetry={() => void load()} />
      </>
    )
  }

  const label = detail.latest_classification
  const labelMeta = label ? CLASSIFICATION_META[label] : null
  const currentClassification = detail.classifications?.find((item) => item.is_current)
  const evidenceItems = detail.evidence ?? []
  const pageItems = detail.pages ?? []
  const sourceItems = detail.sources ?? []
  const reviewItems = detail.reviews ?? []

  return (
    <>
      <Link className="back-link" to="/candidates">
        ← Kembali ke daftar kandidat
      </Link>
      <PageHeader
        eyebrow={`Kandidat #${detail.id}`}
        title={detail.normalized_url || detail.original_url}
        description="Periksa sumber, bukti, klasifikasi, lalu ambil keputusan sebagai operator."
        actions={
          <>
            <a className="btn btn--ghost" href={detail.original_url} target="_blank" rel="noreferrer">
              Buka URL asli
            </a>
            <button
              type="button"
              className="btn btn--primary"
              disabled={busy !== null}
              onClick={() => void handleAnalyze()}
            >
              {busy === 'analyze' ? 'Menganalisis…' : 'Analisis ulang'}
            </button>
          </>
        }
      />

      {!label && (
        <div className="notice notice--warning">
          <strong>Belum dianalisis</strong>
          <p>
            Kandidat ini belum memiliki klasifikasi. Jalankan analisis untuk mengambil halaman
            dan menghasilkan bukti sebelum mengambil keputusan.
          </p>
          <label className="inline-check">
            <input type="checkbox" checked={force} onChange={(event) => setForce(event.target.checked)} />
            Paksa analisis ulang
          </label>
        </div>
      )}

      {formError && <ErrorBanner message={formError} />}

      <div className="grid-2">
        <Panel eyebrow="Ringkasan" title="Identitas kandidat">
          <dl className="detail-grid">
            <div>
              <dt>URL asli</dt>
              <dd className="break-text">{detail.original_url}</dd>
            </div>
            <div>
              <dt>Host</dt>
              <dd>{detail.host}</dd>
            </div>
            <div>
              <dt>Path</dt>
              <dd>{detail.path}</dd>
            </div>
            <div>
              <dt>Jumlah sumber</dt>
              <dd>{detail.source_count}</dd>
            </div>
            <div>
              <dt>Status tinjauan</dt>
              <dd>
                <Badge tone={REVIEW_META[detail.review_status].tone} dot>
                  {REVIEW_META[detail.review_status].label}
                </Badge>
              </dd>
            </div>
            <div>
              <dt>Klasifikasi terbaru</dt>
              <dd>{labelMeta ? <Badge tone={labelMeta.tone}>{labelMeta.label}</Badge> : <span className="muted">Belum dianalisis</span>}</dd>
            </div>
            <div>
              <dt>Skor keyakinan</dt>
              <dd>{formatScore(detail.confidence_score)} <span className="muted">(heuristik)</span></dd>
            </div>
            <div>
              <dt>Sumber klasifikasi</dt>
              <dd>{currentClassification ? CLASSIFICATION_SOURCE_LABEL[currentClassification.source] ?? currentClassification.source : '—'}</dd>
            </div>
            <div>
              <dt>Content hash</dt>
              <dd className="break-text">{detail.content_hash ?? '—'}</dd>
            </div>
            <div>
              <dt>Dilihat pertama</dt>
              <dd>{formatDateTime(detail.first_seen_at)}</dd>
            </div>
            <div>
              <dt>Diperbarui</dt>
              <dd>{formatDateTime(detail.updated_at)}</dd>
            </div>
          </dl>
        </Panel>

        <Panel
          eyebrow="Keputusan operator"
          title="Tinjau kandidat"
          description="Keputusan akhir ada di manusia. AI tidak pernah menyetujui submit."
        >
          <form onSubmit={(event) => void handleReview(event)} className="review-form">
            <fieldset className="decision-group">
              <legend>Keputusan</legend>
              <div className="decision-options">
                {REVIEW_DECISIONS.map((option) => (
                  <label
                    key={option}
                    className={`decision-option ${decision === option ? 'decision-option--active' : ''}`}
                  >
                    <input
                      type="radio"
                      name="decision"
                      value={option}
                      checked={decision === option}
                      onChange={() => setDecision(option)}
                    />
                    <Badge tone={REVIEW_META[option].tone} dot>
                      {REVIEW_META[option].label}
                    </Badge>
                  </label>
                ))}
              </div>
            </fieldset>

            <label className="field">
              <span className="field-label">Nama reviewer</span>
              <input
                className="input"
                value={reviewer}
                onChange={(event) => setReviewer(event.target.value)}
                placeholder="operator"
              />
            </label>

            <label className="field">
              <span className="field-label">Catatan (wajib)</span>
              <textarea
                className="input textarea"
                value={notes}
                onChange={(event) => setNotes(event.target.value)}
                placeholder="Jelaskan dasar keputusan, misalnya bukti deposit dan kata kunci yang cocok."
                rows={4}
                required
              />
            </label>

            <button type="submit" className="btn btn--primary" disabled={busy !== null}>
              {busy === 'review' ? 'Menyimpan…' : 'Simpan keputusan'}
            </button>
          </form>
        </Panel>
      </div>

      <Panel
        eyebrow="Bukti"
        title="Evidence"
        description="Cuplikan mentah, kata kunci yang cocok, kategori indikator, dan sumber URL."
      >
        {evidenceItems.length === 0 ? (
          <p className="muted">Belum ada bukti. Jalankan analisis untuk mengambil konten halaman.</p>
        ) : (
          <div className="evidence-list">
            {evidenceItems.map((item) => (
              <article key={item.id} className="evidence-card">
                <header>
                  <Badge tone="info">{EVIDENCE_KIND_LABEL[item.kind] ?? item.kind}</Badge>
                  <span className="muted">#{item.id} · {formatDateTime(item.created_at)}</span>
                </header>
                <p className="evidence-excerpt">{item.excerpt}</p>
                <div className="chip-list chip-list--tight">
                  {stringList(item.matched_keywords).map((keyword) => (
                    <span key={keyword} className="chip chip--accent">{keyword}</span>
                  ))}
                  {stringList(item.indicator_categories).map((category) => (
                    <span key={category} className="chip chip--subtle">{category}</span>
                  ))}
                </div>
                {item.source_url && (
                  <a className="source-link" href={item.source_url} target="_blank" rel="noreferrer">
                    {item.source_url}
                  </a>
                )}
                {item.screenshot_path && (
                  <div className="screenshot">
                    <img
                      src={apiUrl(`/api/v1/evidence/${item.id}/screenshot`)}
                      alt={`Tangkapan layar bukti ${item.id}`}
                    />
                    <a
                      className="btn btn--ghost btn--small"
                      href={apiUrl(`/api/v1/evidence/${item.id}/screenshot`)}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Lihat screenshot
                    </a>
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </Panel>

      <Panel eyebrow="Konteks" title="Halaman & sumber discovery" description="Daftar halaman yang diambil dan asal kandidat.">
        <div className="grid-2">
          <div>
            <h3 className="subheading">Halaman</h3>
            {pageItems.length === 0 ? (
              <p className="muted">Belum ada halaman yang diambil.</p>
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>URL akhir</th>
                      <th>HTTP</th>
                      <th>Depth</th>
                      <th>Render</th>
                      <th>Diambil</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pageItems.map((page) => (
                      <tr key={page.id}>
                        <td className="break-text">{page.final_url}</td>
                        <td>{page.http_status ?? '—'}</td>
                        <td>{page.depth}</td>
                        <td>{page.rendered ? 'Ya' : 'Tidak'}</td>
                        <td>{formatDateTime(page.fetched_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
          <div>
            <h3 className="subheading">Sumber</h3>
            {sourceItems.length === 0 ? (
              <p className="muted">Belum ada sumber discovery.</p>
            ) : (
              <div className="source-list">
                {sourceItems.map((source) => (
                  <article key={source.id}>
                    <div>
                      <Badge tone="neutral">{source.provider}</Badge>
                      <code>{source.query_text}</code>
                    </div>
                    {source.title && <strong>{source.title}</strong>}
                    {source.snippet && <p>{source.snippet}</p>}
                  </article>
                ))}
              </div>
            )}
          </div>
        </div>
      </Panel>

      <Panel eyebrow="Riwayat" title="Klasifikasi" description="Setiap klasifikasi menyimpan sumber, indikator, dan alasan.">
        {detail.classifications?.length ? (
          <div className="history-list">
            {detail.classifications.map((item) => (
              <article key={item.id} className="history-item">
                <header>
                  <Badge tone={CLASSIFICATION_META[item.classification].tone}>
                    {CLASSIFICATION_META[item.classification].label}
                  </Badge>
                  <span>{CLASSIFICATION_SOURCE_LABEL[item.source] ?? item.source}</span>
                  {item.is_current && <Badge tone="success">Terbaru</Badge>}
                  <span className="muted">{formatDateTime(item.created_at)}</span>
                </header>
                <p>Skor heuristik: {formatScore(item.confidence_score)}</p>
                {item.supporting_evidence.length > 0 && (
                  <p><strong>Bukti pendukung:</strong> {stringList(item.supporting_evidence).join('; ')}</p>
                )}
                {item.matched_indicators.length > 0 && (
                  <p><strong>Indikator cocok:</strong> {stringList(item.matched_indicators).join('; ')}</p>
                )}
                {item.missing_evidence.length > 0 && (
                  <p><strong>Bukti kurang:</strong> {stringList(item.missing_evidence).join('; ')}</p>
                )}
                {item.false_positive_reason && <p><strong>Alasan false positive:</strong> {item.false_positive_reason}</p>}
                <p className="muted">
                  Model: {item.model ?? '—'} · Review manusia wajib: {item.requires_human_review ? 'Ya' : 'Tidak'}
                </p>
              </article>
            ))}
          </div>
        ) : (
          <p className="muted">Belum ada klasifikasi.</p>
        )}
      </Panel>

      <Panel eyebrow="Riwayat" title="Keputusan tinjauan" description="Catatan keputusan disimpan untuk audit.">
        {reviewItems.length ? (
          <div className="history-list">
            {reviewItems.map((item) => (
              <article key={item.id} className="history-item">
                <header>
                  <Badge tone={REVIEW_META[item.decision as ReviewStatus]?.tone ?? 'neutral'}>
                    {REVIEW_META[item.decision as ReviewStatus]?.label ?? item.decision}
                  </Badge>
                  <span>{item.reviewer}</span>
                  <span className="muted">{formatDateTime(item.created_at)}</span>
                </header>
                {item.notes && <p>{item.notes}</p>}
              </article>
            ))}
          </div>
        ) : (
          <p className="muted">Belum ada keputusan tinjauan.</p>
        )}
      </Panel>
    </>
  )
}
