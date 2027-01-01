import { useEffect, useState } from 'react'
import { History } from 'lucide-react'
import { api } from '../api'
import { Badge, Card, EmptyState, ErrorBanner, PageHeader, PageLoader } from '../components/ui'
import { formatDateTime } from '../utils'

export default function AuditTrail() {
  const [items, setItems] = useState(null)
  const [contracts, setContracts] = useState([])
  const [filterContract, setFilterContract] = useState('all')
  const [error, setError] = useState('')

  const load = () => {
    const path = filterContract !== 'all' ? `/audit?contract_id=${filterContract}` : '/audit'
    api
      .get(path)
      .then((d) => {
        setItems(d.items || [])
        setError('')
      })
      .catch((e) => setError(e.message))
  }

  useEffect(() => {
    api
      .get('/contracts')
      .then((d) => setContracts(d.items || []))
      .catch(() => {})
  }, [])

  useEffect(() => {
    load()
  }, [filterContract])

  if (items === null && !error) return <PageLoader label="Loading audit trail…" />

  return (
    <div className="space-y-5">
      <PageHeader
        title="Audit trail"
        subtitle="Every action taken by the agent and by humans, in chronological order. The full decision record for the portfolio."
      />
      <ErrorBanner message={error} />

      <Card className="flex flex-wrap items-center gap-2 p-3">
        <span className="text-xs font-medium text-slate-600">Filter by contract</span>
        <select
          value={filterContract}
          onChange={(e) => setFilterContract(e.target.value)}
          className="rounded-md border border-slate-200 bg-white px-2 py-1.5 text-xs"
        >
          <option value="all">All contracts</option>
          {contracts.map((c) => (
            <option key={c.id} value={c.id}>{c.title} — {c.version_label}</option>
          ))}
        </select>
        <span className="text-xs text-slate-400">{(items || []).length} event(s)</span>
      </Card>

      {(items || []).length === 0 ? (
        <EmptyState icon={History} title="No audit events yet" text="Upload and analyze a contract to start recording activity." />
      ) : (
        <Card className="overflow-hidden">
          <ol className="divide-y divide-slate-100">
            {(items || []).map((e) => (
              <li key={e.id} className="flex gap-3 px-4 py-3">
                <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${e.actor === 'human' ? 'bg-indigo-500' : e.actor === 'system' ? 'bg-slate-300' : 'bg-amber-400'}`} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2 text-sm">
                    <span className="font-medium text-slate-800">{e.action.replace(/_/g, ' ')}</span>
                    {e.contract_title && (
                      <span className="text-xs text-slate-500">· {e.contract_title}</span>
                    )}
                    <Badge tone={e.actor === 'human' ? 'indigo' : e.actor === 'system' ? 'slate' : 'amber'}>{e.actor}</Badge>
                    <span className="text-[11px] text-slate-400">{formatDateTime(e.created_at)}</span>
                  </div>
                  {e.detail && <div className="mt-0.5 text-xs text-slate-500">{e.detail}</div>}
                  <div className="mt-0.5 text-[11px] text-slate-400">
                    {e.entity_type} #{e.entity_id}
                  </div>
                </div>
              </li>
            ))}
          </ol>
        </Card>
      )}
    </div>
  )
}
EOF