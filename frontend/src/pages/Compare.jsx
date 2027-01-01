import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, GitCompareArrows, Layers } from 'lucide-react'
import { api } from '../api'
import { Badge, Button, Card, EmptyState, ErrorBanner, PageHeader, PageLoader, StatusPill } from '../components/ui'
import { titleCase } from '../utils'

export default function Compare() {
  const [contracts, setContracts] = useState([])
  const [a, setA] = useState('')
  const [b, setB] = useState('')
  const [result, setResult] = useState(null)
  const [past, setPast] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const loadContracts = () =>
    api
      .get('/contracts')
      .then((d) => {
        setContracts(d.items || [])
        if (!a && d.items && d.items.length) setA(String(d.items[0].id))
        if (!b && d.items && d.items.length > 1) setB(String(d.items[1].id))
      })
      .catch((e) => setError(e.message))

  const loadPast = () =>
    api
      .get('/comparisons')
      .then((d) => setPast(d.items || []))
      .catch(() => {})

  useEffect(() => {
    loadContracts()
    loadPast()
  }, [])

  const run = async () => {
    if (!a || !b || a === b) {
      setError('Choose two different contracts.')
      return
    }
    setBusy(true)
    setError('')
    setResult(null)
    try {
      const r = await api.post('/compare', { contract_a_id: Number(a), contract_b_id: Number(b) })
      setResult(r)
      await loadPast()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const analyzed = contracts.filter((c) => c.analysis_status === 'done' || c.analysis_status === 'paused')

  return (
    <div className="space-y-5">
      <PageHeader
        title="Compare versions"
        subtitle="Deterministic field and clause diff between two contracts, with an impact note for each change. Text changes are detected by code; impact notes are templates (or AI when a key is configured)."
      />
      <ErrorBanner message={error} />

      <Card className="p-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">Contract A (before)</label>
            <select value={a} onChange={(e) => setA(e.target.value)} className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm">
              {analyzed.map((c) => (
                <option key={c.id} value={c.id}>{c.title} — {c.version_label}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">Contract B (after)</label>
            <select value={b} onChange={(e) => setB(e.target.value)} className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm">
              {analyzed.map((c) => (
                <option key={c.id} value={c.id}>{c.title} — {c.version_label}</option>
              ))}
            </select>
          </div>
        </div>
        <div className="mt-4 flex items-center gap-2">
          <Button onClick={run} disabled={busy || !a || !b || a === b}>
            <GitCompareArrows className="h-4 w-4" />
            {busy ? 'Comparing…' : 'Compare'}
          </Button>
          {analyzed.length < 2 && (
            <span className="text-xs text-amber-600">Analyze at least two contracts first.</span>
          )}
        </div>
      </Card>

      {result && <ResultView result={result} />}

      {past.length > 0 && (
        <Card className="p-5">
          <h2 className="mb-3 text-sm font-semibold text-slate-800">Recent comparisons</h2>
          <ul className="space-y-2">
            {past.map((p) => (
              <li key={p.id} className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-2 text-sm">
                <span className="text-slate-700">
                  {p.title_a} → {p.title_b}
                </span>
                <span className="text-xs text-slate-400">
                  {p.summary.total} change(s) · {new Date(p.created_at).toLocaleString()}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  )
}

function ResultView({ result }) {
  const s = result.summary || {}
  return (
    <div className="space-y-4">
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-slate-900">
            {result.title_a} → {result.title_b}
          </h2>
          <div className="flex flex-wrap gap-2 text-xs">
            <Badge tone="slate">Total {s.total}</Badge>
            <Badge tone="indigo">Fields {s.field_changes}</Badge>
            <Badge tone="emerald">Added {s.clauses_added}</Badge>
            <Badge tone="red">Removed {s.clauses_removed}</Badge>
            <Badge tone="amber">Modified {s.clauses_modified}</Badge>
          </div>
        </div>
      </Card>

      <div className="space-y-3">
        {(result.changes || []).map((ch, i) => (
          <Card key={i} className="p-4">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={ch.type === 'field' ? 'indigo' : ch.type === 'clause_added' ? 'emerald' : ch.type === 'clause_removed' ? 'red' : 'amber'}>
                {titleCase(ch.type)}
              </Badge>
              {ch.label && <span className="text-sm font-semibold text-slate-900">{ch.label}</span>}
              {ch.section && <span className="text-sm font-semibold text-slate-900">{ch.section}</span>}
              {ch.impact_source && (
                <span className="text-[10px] text-slate-400">
                  impact: {ch.impact_source.startsWith('ai:') ? 'AI' : 'template'}
                </span>
              )}
            </div>
            {ch.summary && <p className="mt-1 text-sm text-slate-700">{ch.summary}</p>}
            {(ch.before || ch.after) && (
              <div className="mt-2 grid gap-2 sm:grid-cols-2">
                {ch.before !== undefined && ch.before !== '' && (
                  <div className="rounded-lg border border-red-100 bg-red-50/40 p-2.5 text-xs">
                    <div className="mb-1 font-semibold text-red-700">Before</div>
                    <div className="whitespace-pre-wrap text-slate-700">{String(ch.before).slice(0, 600)}</div>
                  </div>
                )}
                {ch.after !== undefined && ch.after !== '' && (
                  <div className="rounded-lg border border-emerald-100 bg-emerald-50/40 p-2.5 text-xs">
                    <div className="mb-1 font-semibold text-emerald-700">After</div>
                    <div className="whitespace-pre-wrap text-slate-700">{String(ch.after).slice(0, 600)}</div>
                  </div>
                )}
              </div>
            )}
            {ch.impact && (
              <div className="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
                <span className="font-semibold text-slate-700">Impact: </span>
                {ch.impact}
              </div>
            )}
            {(ch.page_a || ch.page_b) && (
              <div className="mt-1 text-[11px] text-slate-400">
                {ch.page_a && <span>page A: {ch.page_a} </span>}
                {ch.page_b && <span>page B: {ch.page_b}</span>}
              </div>
            )}
          </Card>
        ))}
        {(result.changes || []).length === 0 && (
          <EmptyState icon={Layers} title="No changes detected" text="The two contracts look identical in the compared fields and clauses." />
        )}
      </div>
    </div>
  )
}
EOF