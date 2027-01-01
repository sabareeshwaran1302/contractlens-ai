import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { CheckCircle2, Circle, Filter, ListChecks, Search } from 'lucide-react'
import { api } from '../api'
import { Button, Card, EmptyState, ErrorBanner, PageHeader, PageLoader, StatusPill } from '../components/ui'
import { formatDate, daysLabel } from '../utils'

export default function Obligations() {
  const [items, setItems] = useState(null)
  const [contracts, setContracts] = useState([])
  const [error, setError] = useState('')
  const [filterStatus, setFilterStatus] = useState('all')
  const [filterContract, setFilterContract] = useState('all')
  const [query, setQuery] = useState('')

  const load = () =>
    Promise.all([api.get('/obligations'), api.get('/contracts')])
      .then(([o, c]) => {
        setItems(o.items)
        setContracts(c.items)
      })
      .catch((e) => setError(e.message))

  useEffect(() => {
    load()
  }, [])

  const toggle = async (o) => {
    try {
      await api.patch(`/obligations/${o.id}`, { completed: !o.completed })
      load()
    } catch (e) {
      setError(e.message)
    }
  }

  if (!items && !error) return <PageLoader label="Loading obligations…" />

  const filtered = (items || []).filter((o) => {
    if (filterStatus !== 'all' && o.status !== filterStatus) return false
    if (filterContract !== 'all' && String(o.contract_id) !== filterContract) return false
    if (query && !`${o.title} ${o.responsible_party} ${o.beneficiary}`.toLowerCase().includes(query.toLowerCase())) return false
    return true
  })

  const grouped = filtered.reduce((acc, o) => {
    const key = o.responsible_party || 'Unassigned'
    acc[key] = acc[key] || []
    acc[key].push(o)
    return acc
  }, {})

  const total = items ? items.length : 0
  const open = items ? items.filter((o) => !o.completed).length : 0
  const done = total - open

  return (
    <div>
      <PageHeader
        title="Obligations register"
        subtitle="Every duty extracted from every contract, with a responsible party and a timing rule. Obligations are never marked complete by the agent — only by a person."
      />
      <ErrorBanner message={error} />

      <div className="mb-4 grid grid-cols-3 gap-3">
        <Card className="p-4">
          <div className="text-xs font-medium uppercase tracking-wide text-slate-500">Total</div>
          <div className="mt-1 text-2xl font-semibold text-slate-900">{total}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium uppercase tracking-wide text-slate-500">Open</div>
          <div className="mt-1 text-2xl font-semibold text-amber-600">{open}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium uppercase tracking-wide text-slate-500">Completed</div>
          <div className="mt-1 text-2xl font-semibold text-emerald-600">{done}</div>
        </Card>
      </div>

      <Card className="mb-4 flex flex-wrap items-center gap-2 p-3">
        <Filter className="h-4 w-4 text-slate-400" />
        <div className="relative">
          <Search className="pointer-events-none absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search" className="w-44 rounded-md border border-slate-200 bg-white py-1.5 pl-7 pr-2 text-xs outline-none focus:border-indigo-400" />
        </div>
        <select value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)} className="rounded-md border border-slate-200 bg-white px-2 py-1.5 text-xs">
          <option value="all">All statuses</option>
          <option value="Overdue">Overdue</option>
          <option value="Due soon">Due soon</option>
          <option value="Upcoming">Upcoming</option>
          <option value="Completed">Completed</option>
          <option value="Needs review">Needs review</option>
          <option value="Ongoing">Ongoing</option>
        </select>
        <select value={filterContract} onChange={(e) => setFilterContract(e.target.value)} className="rounded-md border border-slate-200 bg-white px-2 py-1.5 text-xs">
          <option value="all">All contracts</option>
          {contracts.map((c) => (
            <option key={c.id} value={c.id}>{c.title} — {c.version_label}</option>
          ))}
        </select>
      </Card>

      {filtered.length === 0 ? (
        <EmptyState icon={ListChecks} title="No obligations match" text="Try changing the filters or search term." />
      ) : (
        <div className="space-y-5">
          {Object.keys(grouped).sort().map((owner) => (
            <div key={owner}>
              <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <ListChecks className="h-3.5 w-3.5" />
                {owner}
                <span className="rounded-full bg-slate-100 px-1.5 text-[10px] text-slate-500">{grouped[owner].length}</span>
              </div>
              <div className="space-y-2">
                {grouped[owner].map((o) => (
                  <Card key={o.id} className={`flex items-start gap-3 p-3 ${o.completed ? 'bg-emerald-50/40' : ''}`}>
                    <button
                      onClick={() => toggle(o)}
                      className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border-2 transition ${
                        o.completed ? 'border-emerald-500 bg-emerald-500 text-white' : 'border-slate-300 text-transparent hover:border-indigo-400'
                      }`}
                      aria-label={o.completed ? 'Mark open' : 'Mark complete'}
                    >
                      {o.completed && <CheckCircle2 className="h-3.5 w-3.5" />}
                      {!o.completed && <Circle className="h-3.5 w-3.5 opacity-0" />}
                    </button>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Link to={`/contracts/${o.contract_id}`} className="text-xs font-medium text-indigo-600 hover:underline">
                          {o.contract_title} {o.version_label ? `· ${o.version_label}` : ''}
                        </Link>
                        <StatusPill status={o.status} />
                        <StatusPill status={o.review_status} />
                        {!o.verified && <span className="text-[11px] text-amber-600">unverified quote</span>}
                      </div>
                      <div className={`mt-1 text-sm font-medium ${o.completed ? 'text-slate-400 line-through' : 'text-slate-800'}`}>{o.title}</div>
                      {o.beneficiary && <div className="text-xs text-slate-500">For: {o.beneficiary}</div>}
                      <div className="mt-1 text-xs text-slate-500">
                        {o.due_date ? (
                          <>
                            Due <span className="font-medium text-slate-700">{formatDate(o.due_date)}</span>
                            {o.days_until !== null && o.days_until !== undefined && <span> · {daysLabel(o.days_until)}</span>}
                            {o.due_rule && <span> · {o.due_rule}</span>}
                          </>
                        ) : o.due_rule ? (
                          <>Rule: {o.due_rule}</>
                        ) : (
                          <span className="italic text-slate-400">No timing stated</span>
                        )}
                        {o.frequency && <span> · {o.frequency}</span>}
                      </div>
                      {o.note && <div className="mt-1 text-[11px] text-amber-700">{o.note}</div>}
                    </div>
                    <div className="shrink-0 text-right text-[11px] text-slate-400">
                      {o.source_quote && <span title={o.source_quote}>p. {o.page || '—'}</span>}
                    </div>
                  </Card>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
