import type { ReactNode } from 'react'
import { CodeIcon, FilterIcon, LayersIcon, ScanIcon } from './Icons'

const FEATURES: { title: string; description: string; icon: ReactNode }[] = [
  {
    title: 'Tavily / SearXNG',
    description: 'Pencarian yang cerdas dan fleksibel.',
    icon: <CodeIcon size={20} />,
  },
  {
    title: 'Scraping Statis + Render JS',
    description: 'Membaca data dari halaman modern.',
    icon: <ScanIcon size={20} />,
  },
  {
    title: 'Bukti Lengkap',
    description: 'Ekstrak, kata kunci, dan screenshot.',
    icon: <LayersIcon size={20} />,
  },
  {
    title: 'Model Free dengan Cache',
    description: 'Lebih hemat sumber daya dan lebih cepat.',
    icon: <span className="lp-feature-stack" aria-hidden="true"><LayersIcon size={20} /></span>,
  },
  {
    title: 'Filter & Prioritas',
    description: 'Atur prioritas kandidat sesuai kebutuhan.',
    icon: <FilterIcon size={20} />,
  },
]

export function LandingFeatures() {
  return (
    <section className="lp-section lp-section--features" id="fitur">
      <div className="lp-section-head">
        <span className="lp-pill lp-pill--light">Fitur Utama</span>
        <h2>Teknologi Andal untuk Hasil Maksimal</h2>
      </div>
      <div className="lp-feature-grid">
        {FEATURES.map((feature) => (
          <article key={feature.title}>
            <span className="lp-feature-icon">{feature.icon}</span>
            <div>
              <h3>{feature.title}</h3>
              <p>{feature.description}</p>
            </div>
          </article>
        ))}
      </div>
    </section>
  )
}
