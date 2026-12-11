import { useEffect, useState } from 'react'
import Inventory from './pages/Inventory'
import Dashboard from './pages/Dashboard'
import Analytics from './pages/Analytics'

const pages = { dashboard: Dashboard, inventory: Inventory, analytics: Analytics }
function currentPage() {
  const key = window.location.hash.slice(1)
  return Object.hasOwn(pages, key) ? key : 'dashboard'
}

export default function App() {
  const [page, setPage] = useState(currentPage)
  useEffect(() => {
    const navigate = () => setPage(currentPage())
    window.addEventListener('hashchange', navigate)
    return () => window.removeEventListener('hashchange', navigate)
  }, [])
  const Page = pages[page]
  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#dashboard" aria-label="Vendalyt home"><span className="brand-mark" aria-hidden="true">V</span>vendalyt<span className="brand-dot">.</span></a>
        <span className="tagline">Track inventory. Understand profit. Sell smarter.</span>
      </header>
      <div className="workspace">
        <aside><p className="nav-label">WORKSPACE</p><nav aria-label="Main navigation">
          {Object.keys(pages).map((key) => <a key={key} href={`#${key}`} aria-current={page === key ? 'page' : undefined}>{key === 'inventory' ? 'Inventory & Sales' : key[0].toUpperCase() + key.slice(1)}</a>)}
        </nav><p className="sidebar-note">A little more organized.<br />A lot more in control.</p></aside>
        <main id="content" key={page}><Page /></main>
      </div>
      <footer>Vendalyt · Your inventory, in perspective.</footer>
    </div>
  )
}
