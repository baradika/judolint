import { Link } from 'react-router-dom'

const LINKS = [
  { label: 'Beranda', href: '#beranda' },
  { label: 'Fitur', href: '#fitur' },
  { label: 'Alur Kerja', href: '#alur-kerja' },
  { label: 'FAQ', href: '#faq' },
]

export function LandingNav({ online }: { online: boolean }) {
  return (
    <header className="lp-nav">
      <Link className="lp-brand" to="/" aria-label="Judolint, ke beranda">
        <img className="lp-logo" src="/logo.svg" alt="" />
        <span>Judolint</span>
      </Link>
      <nav className="lp-nav-links" aria-label="Navigasi landing page">
        {LINKS.map((link) => (
          <a key={link.href} href={link.href}>{link.label}</a>
        ))}
      </nav>
      <div className="lp-nav-right">
        <span className="lp-online">
          <span className="lp-online-dot" aria-hidden="true" />
          {online ? 'Sistem Online' : 'Sistem Offline'}
        </span>
        <Link className="lp-nav-cta" to="/dashboard">
          Buka Konsol Operator <span aria-hidden="true">→</span>
        </Link>
      </div>
    </header>
  )
}
