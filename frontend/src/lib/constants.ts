import type { ClassificationLabel, Job, ReviewStatus } from '../api/types'

type Tone = 'danger' | 'warning' | 'caution' | 'info' | 'neutral' | 'success' | 'muted'

export const CLASSIFICATION_ORDER: ClassificationLabel[] = [
  'HIGH_CONFIDENCE_GAMBLING',
  'PROBABLE_GAMBLING',
  'AFFILIATE_OR_PROMOTION',
  'GAMBLING_RELATED_NON_OPERATOR',
  'INSUFFICIENT_EVIDENCE',
  'UNREACHABLE',
  'NON_GAMBLING',
]

export const CLASSIFICATION_META: Record<ClassificationLabel, { label: string; tone: Tone }> = {
  HIGH_CONFIDENCE_GAMBLING: { label: 'Judi disangka kuat', tone: 'danger' },
  PROBABLE_GAMBLING: { label: 'Kemungkinan judi', tone: 'warning' },
  AFFILIATE_OR_PROMOTION: { label: 'Afiliasi / promosi', tone: 'caution' },
  GAMBLING_RELATED_NON_OPERATOR: { label: 'Terkait judi, bukan operator', tone: 'caution' },
  INSUFFICIENT_EVIDENCE: { label: 'Bukti belum cukup', tone: 'info' },
  UNREACHABLE: { label: 'Tidak dapat dijangkau', tone: 'neutral' },
  NON_GAMBLING: { label: 'Bukan judi', tone: 'muted' },
}

export const REVIEW_META: Record<ReviewStatus, { label: string; tone: Tone }> = {
  NEEDS_REVIEW: { label: 'Perlu ditinjau', tone: 'info' },
  APPROVED: { label: 'Disetujui', tone: 'success' },
  REJECTED: { label: 'Ditolak', tone: 'danger' },
  INSUFFICIENT_EVIDENCE: { label: 'Bukti kurang', tone: 'warning' },
}

export const REVIEW_DECISIONS: ReviewStatus[] = [
  'APPROVED',
  'REJECTED',
  'INSUFFICIENT_EVIDENCE',
]

export const JOB_STATE_META: Record<string, { label: string; tone: Tone }> = {
  QUEUED: { label: 'Dalam antrean', tone: 'neutral' },
  RUNNING: { label: 'Berjalan', tone: 'info' },
  PAUSED: { label: 'Dijeda', tone: 'warning' },
  COMPLETED: { label: 'Selesai', tone: 'success' },
  FAILED: { label: 'Gagal', tone: 'danger' },
  CANCELLED: { label: 'Dibatalkan', tone: 'muted' },
  INTERRUPTED: { label: 'Terputus', tone: 'warning' },
}

export const TERMINAL_JOB_STATES = ['COMPLETED', 'FAILED', 'CANCELLED']

export const DISCOVERY_CATEGORIES = [
  { value: 'direct', label: 'Istilah langsung', hint: 'judi online, slot online, casino' },
  { value: 'slang', label: 'Bahasa gaul', hint: 'gacor, maxwin, rtp live' },
  { value: 'numeric', label: 'Angka khas', hint: '333, 999, 777' },
  { value: 'transaction', label: 'Transaksi', hint: 'deposit qris, withdraw' },
  { value: 'curated', label: 'Kombinasi kurasi', hint: 'pasangan kata siap pakai' },
]

export const CLASSIFICATION_SOURCE_LABEL: Record<string, string> = {
  rules: 'Aturan deterministik',
  ai: 'AI',
  manual: 'Manual',
}

export const EVIDENCE_KIND_LABEL: Record<string, string> = {
  text: 'Teks halaman',
  keyword: 'Kata kunci',
  metadata: 'Metadata',
  search_result: 'Hasil pencarian',
  screenshot: 'Tangkapan layar',
}

export function jobProgress(job: Job): number {
  if (job.state === 'COMPLETED') return 100
  if (job.state === 'QUEUED') return 0
  const match = /scraping kandidat (\d+)\/(\d+)/.exec(job.progress_message)
  if (match) {
    const current = Number(match[1])
    const total = Number(match[2])
    if (total > 0) return Math.min(95, 40 + Math.round((current / total) * 55))
  }
  const options = job.options as { query_limit?: number }
  const stats = job.stats as { search_queries?: number }
  if (typeof options.query_limit === 'number' && options.query_limit > 0) {
    const queries = stats.search_queries ?? 0
    return Math.min(40, Math.round((queries / options.query_limit) * 40))
  }
  return job.state === 'RUNNING' ? 10 : 0
}
