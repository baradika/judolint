import { useState } from 'react'
import type { ReactNode } from 'react'
import { NavLink, useLocation } from 'react-router-dom'

const NAV_ITEMS = [
  { to: '/', label: 'Ringkasan', hint: 'Status & AI', icon: 'overview', end: true },
  { to: '/discovery', label: 'Discovery', hint: 'Cari kandidat baru', icon: 'search', end: false },
  { to: '/jobs', label: 'Job', hint: 'Pantau proses', icon: 'stack', end: false },
  { to: '/candidates', label: 'Kandidat', hint: 'Tinjau bukti', icon: 'list', end: false },
  { to: '/export', label: 'Ekspor', hint: 'Daftar siap submit', icon: 'download', end: false },
]

function NavIcon({ name }: { name: string }) {
  const paths: Record<string, ReactNode> = {
    overview: (
      <>
        <rect x="3" y="3" width="7" height="7" rx="1.5" />
        <rect x="14" y="3" width="7" height="7" rx="1.5" />
        <rect x="3" y="14" width="7" height="7" rx="1.5" />
        <rect x="14" y="14" width="7" height="7" rx="1.5" />
      </>
    ),
    search: (
      <>
        <circle cx="10.5" cy="10.5" r="6.5" />
        <path d="M15.5 15.5 21 21" />
      </>
    ),
    stack: (
      <>
        <path d="m12 3 9 5-9 5-9-5 9-5Z" />
        <path d="m3 12 9 5 9-5" />
        <path d="m3 16 9 5 9-5" />
      </>
    ),
    list: (
      <>
        <path d="M8 6h13M8 12h13M8 18h13" />
        <circle cx="3.5" cy="6" r="0.8" />
        <circle cx="3.5" cy="12" r="0.8" />
        <circle cx="3.5" cy="18" r="0.8" />
      </>
    ),
    download: (
      <>
        <path d="M12 3v12m0 0 5-5m-5 5-5-5" />
        <path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" />
      </>
    ),
  }
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="nav-icon">
      {paths[name]}
    </svg>
  )
}

export function AppShell({ children }: { children: ReactNode }) {
  const location = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)

  const current = NAV_ITEMS.find((item) =>
    item.to === '/'
      ? location.pathname === '/' || location.pathname === '/dashboard'
      : location.pathname.startsWith(item.to),
  )

  return (
    <div className="app-shell">
      {menuOpen && (
        <button
          type="button"
          className="sidebar-backdrop"
          aria-label="Tutup menu"
          onClick={() => setMenuOpen(false)}
        />
      )}
      <aside className={`sidebar ${menuOpen ? 'sidebar--open' : ''}`}>
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            J
          </span>
          <div>
            <strong>JUDOLINT</strong>
            <span>Konsol operator OSINT</span>
          </div>
        </div>

        <nav className="sidebar-nav" aria-label="Navigasi utama">
          <p className="sidebar-group">Ruang kerja</p>
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setMenuOpen(false)}
              className={({ isActive }) => `nav-link ${isActive ? 'nav-link--active' : ''}`}
            >
              <NavIcon name={item.icon} />
              <span className="nav-link-text">
                <strong>{item.label}</strong>
                <small>{item.hint}</small>
              </span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-note">
          <span className="sidebar-note-label">Prinsip verifikasi</span>
          <p>AI tidak pernah menyetujui. Keputusan akhir ada di operator.</p>
        </div>
      </aside>

      <div className="app-main">
        <header className="topbar">
          <button
            type="button"
            className="menu-button"
            aria-label="Buka menu"
            onClick={() => setMenuOpen((open) => !open)}
          >
            <span />
            <span />
            <span />
          </button>
          <div className="breadcrumb">
            <span>Ruang kerja</span>
            <span className="breadcrumb-sep">/</span>
            <strong>{current?.label ?? 'Kandidat'}</strong>
          </div>
          <div className="topbar-right">
            <span className="topbar-chip">Lingkungan lokal</span>
            <span className="avatar" aria-hidden="true">
              OP
            </span>
          </div>
        </header>
        <main className="content">{children}</main>
      </div>
    </div>
  )
}
