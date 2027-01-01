import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, FileText, Search, Trash2, UploadCloud } from 'lucide-react'
import { api } from '../api'
import { Badge, Button, Card, EmptyState, ErrorBanner, PageHeader, PageLoader, RiskMeter, StatusPill } from '../components/ui'
import { formatDate, severityTone } from '../utils'

export default function Contracts() {
  const [items, setItems] = useState(null)
  const [q, setQ] = useState('')
  const [error, setError] = useState('')
  const navigate = useNavigate()

  const load = () =>
    api
      .get('/contracts')
      .then((d) => setItems(d.items))
      .catch((e) => setError(e.message))

  useEffect(() => {
    load()
  }, [])

  const remove = async (c) => {
    if (!window.confirm(`Delete "${c.title}" (${c.version_label}) and all of its analysis?`)) return
    try {
      await api.del(`/contracts/${c.id}`)
      load()
    } catch (e) {
      setError(e.message)
    }
  }

  if (!items && !error) return <PageLoader label="Loading contracts…" />

  const filtered = (items || []).filter((c) =>
    !q || `${c.title} ${c.family} ${c.category} ${c.version_label} ${c.file_name}`.toLowerCase().includes(q.toLowerCase()),
  )

  return (
    <div>
      <PageHeader
        title="Contracts"
        subtitle="Each uploaded document becomes a verified, trackable record: fields, obligations, risk flags and deadlines."
        actions={
          <Button onClick={() => navigate('/upload')}>
            <UploadCloud className="h-4 w-4" /> Upload contract
          </Button>
        }
      />
      <ErrorBanner message={error} />

      {items && items.length === 0 ? (
        <EmptyState icon={FileText} title="No contracts yet" text="Upload a PDF contract or load the sample contracts from the Overview page.">
          <Button onClick={() => navigate('/upload')}>
            <UploadCloud className="h-4 w-4" /> Upload contract
          </Button>
          <Button variant="secondary" onClick={() => navigate('/')}>
            Go to overview
          </Button>
        </EmptyState>
      ) : (
        <>
          <div className="relative mb-4 max-w-sm">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search title, category, version…"
              className="w-full rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm text-slate-700 outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"
            />
          </div>

          <Card className="overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[860px] text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-5 py-3 font-medium">Contract</th>
                    <th className="px-4 py-3 font-medium">Category</th>
                    <th className="px-4 py-3 font-medium">Status</th>
                    <th className="px-4 py-3 font-medium">Risk</th>
                    <th className="px-4 py-3 font-medium">Obligations</th>
                    <th className="px-4 py-3 font-medium">Next deadline</th>
                    <th className="px-4 py-3 font-medium" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filtered.map((c) => (
                    <tr key={c.id} className="hover:bg-slate-50/70">
                      <td className="px-5 py-3.5">
                        <Link to={`/contracts/${c.id}`} className="group block">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="font-medium text-slate-800 group-hover:text-indigo-600">{c.title}</span>
                            {c.version_label && <Badge tone="slate">{c.version_label}</Badge>}
                            {c.is_demo && <Badge tone="violet">Sample</Badge>}
                          </div>
                          <div className="mt-0.5 text-xs text-slate-400">
                            {c.page_count} page(s) · {c.analysis_status === 'done' || c.analysis_status === 'paused' ? `analyzed ${formatDate(c.analyzed_at)}` : c.file_name}
                          </div>
                        </Link>
                      </td>
                      <td className="px-4 py-3.5 text-slate-600">{c.category || '—'}</td>
                      <td className="px-4 py-3.5">
                        <StatusPill status={c.analysis_status} />
                        {c.review_count > 0 && <div className="mt-1 text-[11px] text-amber-600">{c.review_count} review item(s)</div>}
                      </td>
                      <td className="px-4 py-3.5">
                        <RiskMeter score={c.risk_score} level={c.risk_level} />
                      </td>
                      <td className="px-4 py-3.5 text-slate-600">
                        {c.obligations_count}
                        <span className="text-xs text-slate-400"> ({c.completed_obligations} done)</span>
                      </td>
                      <td className="px-4 py-3.5">
                        {c.next_deadline ? (
                          <div>
                            <div className="max-w-[180px] truncate text-xs font-medium text-slate-700">{c.next_deadline.title}</div>
                            <div className="mt-0.5 flex items-center gap-1.5 text-xs text-slate-500">
                              <span>{formatDate(c.next_deadline.date)}</span>
                              <StatusPill status={c.next_deadline.status} />
                            </div>
                          </div>
                        ) : (
                          <span className="text-xs text-slate-400">No dated deadline</span>
                        )}
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex items-center justify-end gap-1">
                          <Link to={`/contracts/${c.id}`} className="rounded-lg p-2 text-slate-400 hover:bg-indigo-50 hover:text-indigo-600" title="Open">
                            <ArrowRight className="h-4 w-4" />
                          </Link>
                          <button onClick={() => remove(c)} className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600" title="Delete">
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                  {filtered.length === 0 && (
                    <tr>
                      <td colSpan={7} className="px-5 py-10 text-center text-sm text-slate-500">
                        No contract matches “{q}”.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  )
}
