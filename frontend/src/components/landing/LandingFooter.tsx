import { Link } from 'react-router-dom'
import { ChatIcon, GithubIcon, SendIcon } from './Icons'

export function LandingFooter() {
  return (
    <footer className="lp-footer">
      <div className="lp-footer-top">
        <Link className="lp-brand" to="/">
          <img className="lp-logo lp-logo--footer" src="/logo.svg" alt="" />
          <span>Judolint</span>
        </Link>
        <p>OSINT · Verifikasi Aman.</p>
        <nav className="lp-footer-links" aria-label="Tautan kaki halaman">
          <a href="#beranda">Beranda</a>
          <a href="#fitur">Fitur</a>
          <a href="#faq">FAQ</a>
          <a href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer">Swagger UI</a>
        </nav>
        <div className="lp-social" aria-label="Media sosial">
          <span aria-label="GitHub"><GithubIcon size={16} /></span>
          <span aria-label="Discord"><ChatIcon size={16} /></span>
          <span aria-label="Telegram"><SendIcon size={16} /></span>
        </div>
      </div>
      <div className="lp-footer-bottom">
        <span>© 2026 Judolint. Dibangun untuk ekosistem digital yang lebih aman.</span>
        <span className="lp-footer-dot" aria-hidden="true" />
      </div>
    </footer>
  )
}
