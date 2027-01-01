import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { CheckCircle2, ShieldAlert, ShieldCheck, XCircle, FileText } from 'lucide-react'
import { api } from '../api'
import { Badge, Button, Card, EmptyState, ErrorBanner, Evidence, PageHeader, PageLoader, StatusPill } from '../components/ui'
import { titleCase } from '../utils'

export default function ReviewQueue() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')
  const [note, setNote] = useState({})

  const load = () =>
    api
      .get('/review')
      .then((d) => {
        setData(d)
        setError('')
      })
      .catch((e) => setError(e.message))

  useEffect(() => {
    load()
  }, [])

  const runDecision = async (runId, decision) => {
    setBusy(`run-${runId}`)
    try {
      await api.post(`/runs/${runId}/decision`, { decision, note: note[`run-${runId}`] || '' })
      setNote((n) => ({ ...n, [`run-${runId}`]: '' }))
      await load()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
    }
  }

  const riskDecision = async (id, decision) => {
    setBusy(`risk-${id}`)
    try {
      await api.post(`/review/risk/${id}`, { decision, note: note[`risk-${id}`] || '' })
      await load()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
    }
  }

  const fieldDecision = async (id, decision) => {
    setBusy(`field-${id}`)
    try {
      await api.post(`/review/field/${id}`, { decision, note: note[`field-${id}`] || '' })
      await load()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
    }
  }

  const obligationDecision = async (id, decision) => {
    setBusy(`ob-${id}`)
    try {
      await api.post(`/review/obligation/${id}`, { decision, note: note[`ob-${id}`] || '' })
      await load()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
    }
  }

  if (!data && !error) return <PageLoader label="Loading review queue…" />

  const counts = (data && data.counts) || {}
  const total =
    (counts.decisions || 0) +
    (counts.risks || 0) +
    (counts.obligations || 0) +
    (counts.fields || 0) +
    (counts.refused || 0)

  return (
    <div className="space-y-5">
      <PageHeader
        title="Review queue"
        subtitle="Items that the agent refused to settle on its own. Human decisions are recorded in the audit trail."
        actions={
          <Button variant="secondary" onClick={load}>
            Refresh
          </Button>
        }
      />
      <ErrorBanner message={error} />

      {total === 0 ? (
        <EmptyState
          icon={ShieldCheck}
          title="Nothing to review"
          text="All extracted items are verified or have already been decided. Run an analysis to populate the queue."
        />
      ) : (
        <>
          {/* Paused runs / human decision gate */}
          {data.decisions && data.decisions.length > 0 && (
            <Section title="Paused analysis runs" icon={ShieldAlert} count={data.decisions.length}>
              {data.decisions.map((d) => {
                const pending = d.pending_decision || {}
                const items = pending.items || []
                return (
                  <Card key={d.run.id} className="border-amber-300 bg-amber-50/40 p-4">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <Link to={`/contracts/${d.contract_id}`} className="text-sm font-semibold text-slate-900 hover:text-indigo-600">
                          {d.contract_label}
                        </Link>
                        <p className="mt-0.5 text-xs text-amber-900/80">{pending.reason}</p>
                      </div>
                      <StatusPill status="paused" />
                    </div>
                    <div className="mt-3 space-y-2">
                      {items.map((it, i) => (
                        <div key={i} className="rounded-lg border border-amber-200 bg-white p-3">
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge tone={it.type === 'risk' ? 'red' : 'amber'}>
                              {it.type === 'risk' ? `${it.severity} · ${it.rule_id}` : 'Unmapped obligation'}
                            </Badge>
                            <span className="text-sm font-semibold text-slate-900">{it.title}</span>
                          </div>
                          {it.explanation && <p className="mt-1 text-sm text-slate-600">{it.explanation}</p>}
                          {it.quote && <div className="mt-2"><Evidence quote={it.quote} page={it.page} compact /></div>}
                        </div>
                      ))}
                    </div>
                    <div className="mt-3">
                      <textarea
                        value={note[`run-${d.run.id}`] || ''}
                        onChange={(e) => setNote((n) => ({ ...n, [`run-${d.run.id}`]: e.target.value }))}
                        rows={2}
                        placeholder="Decision note (optional)"
                        className="w-full rounded-lg border border-amber-200 bg-white px-3 py-2 text-sm outline-none focus:border-amber-400"
                      />
                    </div>
                    <div className="mt-2 flex flex-wrap gap-2">
                      <Button variant="success" onClick={() => runDecision(d.run.id, 'confirm')} disabled={busy === `run-${d.run.id}`}>Confirm & resume</Button>
                      <Button variant="secondary" onClick={() => runDecision(d.run.id, 'reject')} disabled={busy === `run-${d.run.id}`}>Reject items</Button>
                    </div>
                  </Card>
                )
              })}
            </Section>
          )}

          {/* Risks */}
          {data.risks && data.risks.length > 0 && (
            <Section title="Risk flags needing confirmation" icon={ShieldAlert} count={data.risks.length}>
              {data.risks.map((r) => (
                <Card key={r.id} className="p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={r.severity === 'high' ? 'red' : r.severity === 'medium' ? 'amber' : 'slate'}>{r.severity} severity</Badge>
                        <span className="font-mono text-[11px] text-slate-400">{r.rule_id}</span>
                        <span className="text-sm font-semibold text-slate-900">{r.title}</span>
                      </div>
                      <p className="mt-1 text-sm text-slate-600">{r.explanation}</p>
                      {r.source_quote && <div className="mt-2"><Evidence quote={r.source_quote} page={r.page} compact /></div>}
                      <Link to={`/contracts/${r.contract_id}`} className="mt-1 inline-block text-xs text-indigo-600 hover:underline">Open contract</Link>
                    </div>
                    <StatusPill status={r.review_status} />
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <Button variant="success" size="sm" onClick={() => riskDecision(r.id, 'confirm')} disabled={busy === `risk-${r.id}`}>Confirm</Button>
                    <Button variant="secondary" size="sm" onClick={() => riskDecision(r.id, 'reject')} disabled={busy === `risk-${r.id}`}>Reject</Button>
                  </div>
                </Card>
              ))}
            </Section>
          )}

          {/* Fields */}
          {data.fields && data.fields.length > 0 && (
            <Section title="Fields that need human review" icon={FileText} count={data.fields.length}>
              {data.fields.map((f) => (
                <Card key={f.id} className="p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">{f.label}</div>
                      <div className="mt-1 text-sm font-medium text-slate-800">{f.value}</div>
                      {f.source_quote && <div className="mt-2"><Evidence quote={f.source_quote} page={f.page} compact /></div>}
                      <div className="mt-1 text-[11px] text-slate-400">{f.contract_title} · {f.note}</div>
                    </div>
                    <StatusPill status={f.review_status} />
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <Button variant="success" size="sm" onClick={() => fieldDecision(f.id, 'approve')} disabled={busy === `field-${f.id}`}>Approve</Button>
                    <Button variant="secondary" size="sm" onClick={() => fieldDecision(f.id, 'reject')} disabled={busy === `field-${f.id}`}>Reject</Button>
                  </div>
                </Card>
              ))}
            </Section>
          )}

          {/* Obligations */}
          {data.obligations && data.obligations.length > 0 && (
            <Section title="Obligations needing review" icon={CheckCircle2} count={data.obligations.length}>
              {data.obligations.map((o) => (
                <Card key={o.id} className="p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="text-sm font-semibold text-slate-900">{o.title}</div>
                      <div className="mt-1 text-xs text-slate-500">{o.contract_title} · responsible: {o.responsible_party || 'not identified'}</div>
                      {o.source_quote && <div className="mt-2"><Evidence quote={o.source_quote} page={o.page} compact /></div>}
                    </div>
                    <StatusPill status={o.review_status} />
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <Button variant="success" size="sm" onClick={() => obligationDecision(o.id, 'approve')} disabled={busy === `ob-${o.id}`}>Approve</Button>
                    <Button variant="secondary" size="sm" onClick={() => obligationDecision(o.id, 'reject')} disabled={busy === `ob-${o.id}`}>Reject</Button>
                  </div>
                </Card>
              ))}
            </Section>
          )}

          {/* Refused */}
          {data.refused && data.refused.length > 0 && (
            <Section title="Refused claims" icon={XCircle} count={data.refused.length}>
              <p className="mb-3 text-xs text-slate-500">These quotes could not be located in the source document. The claims were refused and are shown here for transparency.</p>
              {data.refused.map((v) => (
                <Card key={v.id} className="border-red-200 p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="text-xs font-semibold uppercase tracking-wide text-red-600">{v.item_type} · {v.item_label}</div>
                      <div className="mt-1 text-sm italic text-slate-600">“{v.quote}”</div>
                      <div className="mt-1 text-[11px] text-slate-400">{v.contract_title} · {v.note}</div>
                    </div>
                  </div>
                </Card>
              ))}
            </Section>
          )}
        </>
      )}
    </div>
  )
}

function Section({ title, icon: Icon, count, children }) {
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <Icon className="h-4 w-4 text-slate-400" />
        <h2 className="text-sm font-semibold text-slate-800">{title}</h2>
        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-500">{count}</span>
      </div>
      {children}
    </div>
  )
}
EOF