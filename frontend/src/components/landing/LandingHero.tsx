import { Link } from 'react-router-dom'

export function LandingHero() {
  return (
    <section className="lp-hero" id="beranda">
      <div className="lp-hero-inner">
        <div className="lp-hero-copy">
          <span className="lp-pill">OSINT · Anti Judi Online</span>
          <h1>
            Temukan &amp; verifikasi situs judi online <em>lebih cepat</em>
          </h1>
          <p>
            Judolint membantu Anda mencari, mengumpulkan, dan memverifikasi situs judi online
            secara otomatis dengan teknologi OSINT dan scraping modern.
          </p>
          <Link className="lp-button lp-button--dark" to="/dashboard">
            Buka Konsol Operator <span aria-hidden="true">→</span>
          </Link>
        </div>
      </div>
    </section>
  )
}
