import { Link } from 'react-router-dom'
import type { SystemStatus } from '../../api/types'
import { formatNumber } from '../../lib/format'
import { ArrowIcon, CheckIcon } from './Icons'

export function LandingStatus({ system }: { system: SystemStatus }) {
  const counts = system.counts
  const items = [
    {
      label: 'Backend',
      value: 'Online',
      note: '↑ terhubung',
      tone: 'green' as const,
    },
    {
      label: 'Worker',
      value: system.worker_running ? 'Aktif' : 'Tidak aktif',
      note: `${formatNumber(counts.jobs_running)} tasks`,
      tone: 'blue' as const,
    },
    {
      label: 'Kandidat',
      value: formatNumber(counts.candidates),
      note: `${formatNumber(counts.candidates_needs_review)} perlu tinjauan`,
      tone: 'violet' as const,
    },
    {
      label: 'Disetujui',
      value: formatNumber(counts.candidates_approved),
      note: 'siap diekspor',
      tone: 'green' as const,
    },
  ]

  return (
    <section className="lp-status" id="status">
      <div className="lp-status-intro">
        <span className="lp-pill lp-pill--light">Status Sistem</span>
        <h2>Status Backend Secara Real-Time</h2>
        <p>Pantau kondisi sistem dan progres pencarian secara langsung.</p>
        <Link className="lp-button lp-button--outline" to="/dashboard">
          Lihat Detail <ArrowIcon size={16} />
        </Link>
      </div>
      <div className="lp-status-metrics">
        {items.map((item) => (
          <div key={item.label}>
            <span className={`lp-status-dot lp-status-dot--${item.tone}`} aria-hidden="true" />
            <span className="lp-status-label">{item.label}</span>
            <strong>{item.value}</strong>
            <small className={item.tone === 'green' ? 'lp-status-note--up' : ''}>
              {item.note}
            </small>
          </div>
        ))}
      </div>
      <span className="lp-status-check" aria-hidden="true"><CheckIcon size={26} /></span>
    </section>
  )
}
