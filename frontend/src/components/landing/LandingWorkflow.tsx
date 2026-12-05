import { CodeIcon, DownloadIcon, ScanIcon, SearchIcon, UserIcon } from './Icons'
import type { ReactNode } from 'react'

const STEPS: { number: string; title: string; description: string; icon: ReactNode }[] = [
  {
    number: '1',
    title: 'Discovery',
    description: 'Menemukan kandidat menggunakan Tavily / SearXNG.',
    icon: <SearchIcon size={20} />,
  },
  {
    number: '2',
    title: 'Scraping & Bukti',
    description: 'Mengumpulkan data berupa excerpt, screenshot.',
    icon: <CodeIcon size={20} />,
  },
  {
    number: '3',
    title: 'Klasifikasi',
    description: 'Mengolah dengan aturan dan AI.',
    icon: <ScanIcon size={20} />,
  },
  {
    number: '4',
    title: 'Review Manusia',
    description: 'Memastikan hasil berkualitas.',
    icon: <UserIcon size={20} />,
  },
  {
    number: '5',
    title: 'Ekspor',
    description: 'Unduh dalam format TXT/CSV.',
    icon: <DownloadIcon size={20} />,
  },
]

export function LandingWorkflow() {
  return (
    <section className="lp-section" id="alur-kerja">
      <div className="lp-section-head">
        <span className="lp-pill lp-pill--light">5 Langkah Sederhana</span>
        <h2>Alur Kerja yang Efisien</h2>
      </div>
      <div className="lp-steps">
        {STEPS.map((step, index) => (
          <div className="lp-step-wrap" key={step.number}>
            <article className="lp-step">
              <span className="lp-step-number">{step.number}</span>
              <span className="lp-step-icon">{step.icon}</span>
              <h3>{step.title}</h3>
              <p>{step.description}</p>
            </article>
            {index < STEPS.length - 1 && (
              <span className="lp-step-arrow" aria-hidden="true">→</span>
            )}
          </div>
        ))}
      </div>
    </section>
  )
}
