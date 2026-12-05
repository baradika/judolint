import { ArrowIcon, CheckIcon, WarningIcon } from './Icons'

export function LandingProblemSolution() {
  return (
    <section className="lp-problem">
      <article className="lp-problem-card">
        <span className="lp-problem-icon lp-problem-icon--warn"><WarningIcon size={20} /></span>
        <div>
          <span className="lp-card-label">Masalah</span>
          <h3>Pencarian manual lambat</h3>
          <p>Mencari dan memverifikasi situs judi online satu per satu memakan waktu dan tenaga.</p>
        </div>
      </article>
      <span className="lp-problem-arrow" aria-hidden="true"><ArrowIcon size={20} /></span>
      <article className="lp-problem-card lp-problem-card--solution">
        <span className="lp-problem-icon lp-problem-icon--check"><CheckIcon size={20} /></span>
        <div>
          <span className="lp-card-label">Solusi</span>
          <h3>Alur OSINT terotomatisasi</h3>
          <p>Dari pencarian hingga daftar siap submit, dalam satu alur yang efisien.</p>
        </div>
        <span className="lp-solution-art" aria-hidden="true">
          <i /><i /><i /><b><CheckIcon size={22} /></b>
        </span>
      </article>
    </section>
  )
}
