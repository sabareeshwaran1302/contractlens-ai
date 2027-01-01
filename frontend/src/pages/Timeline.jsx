import { useEffect, useState } from 'react'
import { CalendarClock } from 'lucide-react'
import { api } from '../api'
import { Card, EmptyState, PageHeader, PageLoader, StatusPill } from '../components/ui'
import { formatDate, daysLabel } from '../utils'

export default function Timeline() {
  const [items, setItems] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .get('/deadlines')
      .then((d) => setItems(d.items))
      .catch((e) => setError(e.message))
  }, [])

  if (error) return <div className="text-sm text-red-600">{error}</div>
  if (!items) return <PageLoader label="Loading timeline…" />

  // Group by month
  const groups = items.reduce((acc, d) => {
    const key = (d.date || '').slice(0, 7)
    acc[key] = acc[key] || []
    acc[key].push(d)
    return acc
  }, {})
  const keys = Object.keys(groups).sort()

  const today = new Date()
  const currentMonth = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}`

  return (
    <div>
      <PageHeader
        title="Deadline timeline"
        subtitle="Every expiration, renewal notice window and dated obligation across the portfolio, in date order. Relative rules (e.g. “within 10 days after each quarter”) are never turned into invented dates."
      />
      {items.length === 0 ? (
        <EmptyState icon={CalendarClock} title="No deadlines" text="Analyze a contract to see its deadlines here." />
      ) : (
        <div className="space-y-6">
          {keys.map((key) => (
            <div key={key}>
              <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <CalendarClock className="h-3.5 w-3.5" />
                {formatDate(`${key}-01`).replace(/^\d+\s/, (m) => m)}
                {key === currentMonth && <span className="rounded-full bg-indigo-100 px-1.5 py-0.5 text-[10px] font-medium text-indigo-700">This month</span>}
              </div>
              <div className="space-y-2">
                {groups[key].map((d) => (
                  <Card key={d.key} className={`flex items-center gap-4 p-3 ${d.status === 'Overdue' ? 'border-red-200 bg-red-50/40' : d.status === 'Due soon' ? 'border-amber-200 bg-amber-50/30' : ''}`}>
                    <div className="flex w-16 shrink-0 flex-col items-center">
                      <div className="text-2xl font-semibold leading-none text-slate-800">{formatDate(d.date).split(' ')[0]}</div>
                      <div className="text-[10px] uppercase tracking-wide text-slate-400">{formatDate(d.date).split(' ')[1]}</div>
                    </div>
                    <div className="h-10 w-px shrink-0 bg-slate-200" />
                    <div className="min-w-0 flex-1">
                      <div className="text-sm font-medium text-slate-800">{d.title}</div>
                      <div className="mt-0.5 text-xs text-slate-500">
                        {d.contract_title}
                        {d.days_until !== null && d.days_until !== undefined && <span> · {daysLabel(d.days_until)}</span>}
                      </div>
                      <div className="mt-0.5 text-[11px] text-slate-400">
                        {d.kind} · {d.source}
                        {d.page && <span> · p. {d.page}</span>}
                      </div>
                    </div>
                    <StatusPill status={d.status} />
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
