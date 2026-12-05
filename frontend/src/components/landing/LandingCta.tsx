import { Link } from 'react-router-dom'
import { ShieldIcon } from './Icons'

export function LandingCta() {
  return (
    <section className="lp-cta">
      <div>
        <h3>Siap memulai?</h3>
        <p>
          Gunakan Judolint sekarang untuk mempercepat proses pencarian dan verifikasi situs judi online.
        </p>
        <Link className="lp-button lp-button--light" to="/dashboard">
          Buka Konsol Operator <span aria-hidden="true">→</span>
        </Link>
      </div>
      <span className="lp-cta-mark" aria-hidden="true"><ShieldIcon size={54} /></span>
    </section>
  )
}
