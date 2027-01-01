import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  BadgeCheck,
  CalendarClock,
  FileText,
  GitCompareArrows,
  History,
  LayoutDashboard,
  ListChecks,
  MessageSquareText,
  Scale,
  Settings as SettingsIcon,
  ShieldAlert,
  UploadCloud,
} from 'lucide-react'
import { api } from '../api'

const NAV = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/contracts', label: 'Contracts', icon: FileText },
  { to: '/upload', label: 'Upload Contract', icon: UploadCloud },
  { to: '/obligations', label: 'Obligations', icon: ListChecks },
  { to: '/timeline', label: 'Timeline', icon: CalendarClock },
  { to: '/review', label: 'Review Queue', icon: ShieldAlert, badge: 'review' },
  { to: '/compare', label: 'Compare Versions', icon: GitCompareArrows },
  { to: '/assistant', label: 'AI Assistant', icon: MessageSquareText },
  { to: '/trust', label: 'Trust & Evaluation', icon: BadgeCheck },
  { to: '/audit', label: 'Audit Trail', icon: History },
  { to: '/settings', label: 'Settings', icon: SettingsIcon },
]

function pageTitle(pathname) {
  if (pathname.startsWith('/contracts/')) return 'Contract Detail'
  const found = NAV.find((n) => (n.end ? pathname === n.to : pathname.startsWith(n.to) && n.to !== '/'))
  return found ? found.label : 'Overview'
}

export default function Layout() {
  const location = useLocation()
  const [reviewCount, setReviewCount] = useState(0)
  const [meta, setMeta] = useState(null)

  useEffect(() => {
    let active = true
    Promise.all([api.get('/meta').catch(() => null), api.get('/review').catch(() => null)])
      .then(([m, r]) => {
        if (!active) return
        if (m) setMeta(m)
        if (r && r.counts) {
          const c = r.counts
          setReviewCount((c.decisions || 0) + (c.risks || 0) + (c.obligations || 0) + (c.fields || 0))
        }
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [location.pathname])

  const navLink = (item, mobile = false) => {
    const Icon = item.icon
    return (
      <NavLink
        key={item.to}
        to={item.to}
        end={item.end}
        className={({ isActive }) =>
          mobile
            ? `flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium ${isActive ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'}`
            : `group flex items-center justify-between rounded-lg px-3 py-2 text-sm transition ${
                isActive ? 'bg-indigo-600 text-white shadow-sm' : 'text-slate-300 hover:bg-slate-800 hover:text-white'
              }`
        }
      >
        <span className="flex items-center gap-2.5">
          <Icon className="h-4 w-4" />
          {item.label}
        </span>
        {item.badge === 'review' && reviewCount > 0 && !mobile && (
          <span className="rounded-full bg-amber-400 px-1.5 py-0.5 text-[10px] font-semibold text-slate-900">{reviewCount}</span>
        )}
      </NavLink>
    )
  }

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Sidebar (desktop) */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 flex-col bg-slate-900 lg:flex">
        <div className="flex items-center gap-2.5 px-5 py-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500 text-white shadow">
            <Scale className="h-5 w-5" />
          </div>
          <div>
            <div className="text-[15px] font-semibold leading-tight text-white">ContractLens</div>
            <div className="text-[11px] text-slate-400">Contract intelligence</div>
          </div>
        </div>
        <nav className="thin-scroll flex-1 space-y-0.5 overflow-y-auto px-3 pb-4">
          {NAV.map((item) => navLink(item))}
        </nav>
        <div className="border-t border-slate-800 px-4 py-4 text-[11px] leading-relaxed text-slate-400">
          <div className="mb-1 flex items-center gap-1.5">
            <span className={`h-2 w-2 rounded-full ${meta && meta.llm_enabled ? 'bg-emerald-400' : 'bg-amber-400'}`} />
            <span className="font-medium text-slate-300">
              {meta ? (meta.llm_enabled ? `LLM: ${meta.providers_available.join(' → ')}` : 'Offline mode · deterministic') : 'Connecting…'}
            </span>
          </div>
          <div>The model proposes. The code verifies. The human decides.</div>
        </div>
      </aside>

      {/* Main */}
      <div className="flex min-w-0 flex-1 flex-col lg:pl-60">
        {/* Mobile nav */}
        <div className="sticky top-0 z-20 border-b border-slate-200 bg-white/90 px-3 py-2 backdrop-blur lg:hidden">
          <div className="mb-2 flex items-center gap-2 px-1">
            <div className="flex h-7 w-7 items-center justify-center rounded-md bg-indigo-500 text-white">
              <Scale className="h-4 w-4" />
            </div>
            <span className="text-sm font-semibold text-slate-900">ContractLens</span>
          </div>
          <div className="thin-scroll flex gap-1 overflow-x-auto pb-1">{NAV.map((item) => navLink(item, true))}</div>
        </div>

        {/* Topbar (desktop) */}
        <header className="sticky top-0 z-10 hidden items-center justify-between border-b border-slate-200 bg-white/80 px-8 py-3 backdrop-blur lg:flex">
          <div className="text-sm font-medium text-slate-500">{pageTitle(location.pathname)}</div>
          <div className="flex items-center gap-3 text-xs text-slate-500">
            <span>{new Date().toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' })}</span>
            {reviewCount > 0 && (
              <Link to="/review" className="rounded-full bg-amber-100 px-2.5 py-1 font-medium text-amber-800 hover:bg-amber-200">
                {reviewCount} item{reviewCount === 1 ? '' : 's'} need attention
              </Link>
            )}
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
        <footer className="border-t border-slate-200 px-6 py-4 text-center text-[11px] text-slate-400">
          ContractLens is a decision-support prototype, not legal advice. Every extracted fact links back to its source passage. Legal review stays with qualified professionals.
        </footer>
      </div>
    </div>
  )
}
