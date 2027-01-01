import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowLeft,
  BadgeCheck,
  CalendarClock,
  CheckCircle2,
  FileText,
  ListChecks,
  MessageSquareText,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Trash2,
  Users,
  XCircle,
  History,
  Layers,
} from 'lucide-react'
import { api } from '../api'
import {
  Alert,
  Badge,
  Button,
  Card,
  DeadlineRow,
  ErrorBanner,
  Evidence,
  PageLoader,
  RiskMeter,
  SectionCard,
  Spinner,
  StatusPill,
  statusLabel,
} from '../components/ui'
import { daysLabel, formatDate, formatDateTime, severityTone, titleCase } from '../utils'

const TABS = [
  { key: 'overview', label: 'Overview', icon: FileText },
  { key: 'fields', label: 'Fields & evidence', icon: Layers },
  { key: 'obligations', label: 'Obligations', icon: ListChecks },
  { key: 'risks', label: 'Risk flags', icon: ShieldAlert },
  { key: 'verifier', label: 'Verifier log', icon: BadgeCheck },
  { key: 'pages', label: 'Source pages', icon: FileText },
]

function Metric({ label, value, sub, tone }) {
  return (
    <div className="rounded-lg border border-slate-100 bg-slate-50/60 px-3 py-2.5">
      <div className="text-[11px] font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className={`mt-1 text-sm font-medium ${tone || 'text-slate-800'}`}>{value || '—'}</div>
      {sub && <div className="mt-0.5 text-[11px] text-slate-400">{sub}</div>}
    </div>
  )
}

export default function ContractDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [detail, setDetail] = useState(null)
  const [error, setError] = useState('')
  const [tab, setTab] = useState('overview')
  const [busy, setBusy] = useState(false)
  const [decisionNote, setDecisionNote] = useState('')

  const refresh = useCallback(
    () =>
      api
        .get(`/contracts/${id}`)
        .then((d) => {
          setDetail(d)
          setError('')
          return d
        })
        .catch((e) => {
          setError(e.message)
        }),
    [id],
  )

  useEffect(() => {
    refresh()
  }, [refresh])

  // Poll the run while analysis is in progress
  useEffect(() => {
    if (!detail || !['processing', 'queued'].includes(detail.analysis_status)) return undefined
    const t = setInterval(() => {
      api
        .get(`/contracts/${id}/run`)
        .then((r) => {
          if (['processing', 'queued'].includes(r.analysis_status)) {
            setDetail((d) => (d ? { ...d, analysis_status: r.analysis_status, run: r.run, error: r.error } : d))
          } else {
            clearInterval(t)
            refresh()
          }
        })
        .catch(() => {})
    }, 700)
    return () => clearInterval(t)
  }, [detail && detail.analysis_status, id, refresh])

  const decide = async (decision) => {
    if (!detail || !detail.run || busy) return
    setBusy(true)
    setError('')
    try {
      await api.post(`/runs/${detail.run.id}/decision`, { decision, note: decisionNote })
      setDecisionNote('')
      await refresh()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const reanalyze = async () => {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      await api.post(`/contracts/${id}/analyze`)
      await refresh()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const remove = async () => {
    if (!window.confirm(`Delete "${detail.title}" (${detail.version_label}) and all its analysis?`)) return
    try {
      await api.del(`/contracts/${id}`)
      navigate('/contracts')
    } catch (e) {
      setError(e.message)
    }
  }

  if (!detail && !error) return <PageLoader label="Loading contract…" />
  if (!detail) return <ErrorBanner message={error} />

  const m = detail.metrics || {}
  const run = detail.run
  const pending = run && run.status === 'paused' ? run.pending_decision || {} : null
  const pendingItems = (pending && pending.items) || []
  const verifiedFields = detail.fields.filter((f) => f.verified && f.review_status === 'auto').length
  const logs = detail.verifier_logs || []
  const logCounts = {
    verified: logs.filter((l) => l.status === 'verified').length,
    needs_review: logs.filter((l) => l.status === 'needs_review').length,
    refused: logs.filter((l) => l.status === 'refused').length,
  }
  const isProcessing = ['processing', 'queued'].includes(detail.analysis_status)

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <Link to="/contracts" className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-indigo-600">
          <ArrowLeft className="h-4 w-4" /> All contracts
        </Link>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" onClick={() => navigate(`/assistant?contract=${detail.id}`)}>
            <MessageSquareText className="h-4 w-4" /> Ask AI
          </Button>
          <Button variant="secondary" onClick={reanalyze} disabled={busy || isProcessing}>
            <RefreshCw className={`h-4 w-4 ${isProcessing ? 'animate-spin' : ''}`} /> Re-analyze
          </Button>
          <Button variant="ghost" onClick={remove} className="text-red-600 hover:bg-red-50" title="Delete contract">
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </div>

      <ErrorBanner message={error} />

      {/* Header */}
      <Card className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{detail.title}</h1>
              {detail.version_label && <Badge tone="indigo">{detail.version_label}</Badge>}
              {detail.category && <Badge tone="slate">{detail.category}</Badge>}
              {detail.is_demo && <Badge tone="violet">Sample data</Badge>}
            </div>
            <div className="mt-1.5 text-xs text-slate-500">
              {detail.file_name} · {detail.page_count} page(s) · uploaded {formatDateTime(detail.uploaded_at)}
              {detail.analyzed_at && <span> · analyzed {formatDateTime(detail.analyzed_at)}</span>}
              {detail.provider && <span> · extractor: {detail.provider}</span>}
            </div>
          </div>
          <div className="flex flex-col items-end gap-2">
            <StatusPill status={detail.analysis_status} />
            <RiskMeter score={detail.risk_score} level={detail.risk_level} />
          </div>
        </div>
      </Card>

      {/* Processing */}
      {isProcessing && (
        <Card className="p-5">
          <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-800">
            <Spinner label="The agent is analyzing this contract…" />
          </div>
          <ol className="space-y-2">
            {(run && run.steps) &&
              run.steps.map((s, i) => (
                <li key={i} className="flex items-start gap-2.5 text-sm">
                  <CheckCircle2 className={`mt-0.5 h-4 w-4 shrink-0 ${s.status === 'done' ? 'text-emerald-500' : s.status === 'failed' ? 'text-red-500' : 'text-amber-500'}`} />
                  <div>
                    <span className="font-medium text-slate-700">{s.label}</span>
                    {s.detail && <span className="text-slate-500"> — {s.detail}</span>}
                  </div>
                </li>
              ))}
            <li className="flex items-center gap-2.5 text-sm text-slate-400">
              <span className="h-4 w-4 rounded-full border-2 border-slate-200 border-t-indigo-500 animate-spin" />
              Working…
            </li>
          </ol>
        </Card>
      )}

      {/* Failed */}
      {detail.analysis_status === 'failed' && (
        <Alert tone="red" title="Analysis failed">
          <p className="mt-0.5">{detail.error || 'Unknown error.'}</p>
        </Alert>
      )}

      {/* Human decision gate */}
      {pending && (
        <Card className="border-amber-300 bg-amber-50/50 p-5">
          <div className="flex items-start gap-3">
            <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
            <div className="min-w-0 flex-1">
              <h2 className="text-base font-semibold text-amber-950">The agent paused. A human decision is needed.</h2>
              <p className="mt-0.5 text-sm text-amber-900/80">{pending.reason}</p>
              <div className="mt-4 space-y-3">
                {pendingItems.map((it, i) => (
                  <div key={i} className="rounded-lg border border-amber-200 bg-white p-3.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone={it.type === 'risk' ? 'red' : 'amber'}>
                        {it.type === 'risk' ? `${it.severity} severity · ${it.rule_id}` : 'Unmapped obligation'}
                      </Badge>
                      <span className="text-sm font-semibold text-slate-900">{it.title}</span>
                    </div>
                    {it.explanation && <p className="mt-1 text-sm text-slate-600">{it.explanation}</p>}
                    {it.quote && (
                      <div className="mt-2">
                        <Evidence quote={it.quote} page={it.page} compact />
                      </div>
                    )}
                    {it.question && <p className="mt-2 text-xs italic text-slate-500">Ask: {it.question}</p>}
                  </div>
                ))}
              </div>
              <div className="mt-4">
                <label className="mb-1 block text-xs font-medium text-amber-900">Decision note (optional, saved to the audit trail)</label>
                <textarea
                  value={decisionNote}
                  onChange={(e) => setDecisionNote(e.target.value)}
                  rows={2}
                  placeholder="e.g. Reviewed with head of procurement; we accept the renewal risk."
                  className="w-full rounded-lg border border-amber-200 bg-white px-3 py-2 text-sm outline-none focus:border-amber-400 focus:ring-2 focus:ring-amber-100"
                />
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button variant="success" onClick={() => decide('confirm')} disabled={busy}>
                  <CheckCircle2 className="h-4 w-4" /> Confirm & resume the run
                </Button>
                <Button variant="secondary" onClick={() => decide('reject')} disabled={busy}>
                  <XCircle className="h-4 w-4" /> Reject these items
                </Button>
                <span className="self-center text-xs text-amber-900/70">
                  Confirmed items enter the active register. Rejected items are excluded and stay in the audit trail.
                </span>
              </div>
            </div>
          </div>
        </Card>
      )}

      {/* Tabs */}
      <div className="flex gap-1 overflow-x-auto border-b border-slate-200">
        {TABS.map((t) => {
          const Icon = t.icon
          const counts = t.key === 'obligations' ? detail.obligations.length : t.key === 'risks' ? detail.risks.length : t.key === 'verifier' ? logs.length : null
          return (
            <button
              key={t.key}
              onClick={() => setTab(t.key)}
              className={`inline-flex shrink-0 items-center gap-1.5 border-b-2 px-3.5 py-2.5 text-sm font-medium transition ${
                tab === t.key ? 'border-indigo-600 text-indigo-700' : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              <Icon className="h-4 w-4" />
              {t.label}
              {counts !== null && <span className="rounded-full bg-slate-100 px-1.5 text-[11px] text-slate-500">{counts}</span>}
            </button>
          )
        })}
      </div>

      {/* ---------- OVERVIEW ---------- */}
      {tab === 'overview' && (
        <div className="grid gap-5 lg:grid-cols-3">
          <div className="space-y-5 lg:col-span-2">
            <SectionCard title="Executive summary" icon={Sparkles} action={<Badge tone="emerald">Generated in code from verified fields</Badge>}>
              <p className="text-sm leading-relaxed text-slate-700">{detail.summary || 'No summary yet.'}</p>
            </SectionCard>

            <SectionCard title="Key contract facts (computed in code)" icon={CalendarClock}>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <Metric label="Effective date" value={m.effective_date ? formatDate(m.effective_date) : 'Not specified'} />
                <Metric
                  label="Expiration date"
                  value={m.expiration_date ? formatDate(m.expiration_date) : 'Not specified'}
                  sub={m.days_to_expiry !== null && m.days_to_expiry !== undefined ? daysLabel(m.days_to_expiry) : ''}
                />
                <Metric
                  label="Non-renewal notice due"
                  value={m.renewal_notice_deadline ? formatDate(m.renewal_notice_deadline) : '—'}
                  sub={m.renewal_notice_deadline ? `${m.renewal_notice_days || ''} days before expiry` : m.auto_renewal ? '' : 'No auto-renewal'}
                />
                <Metric label="Payment term" value={m.payment_term_days ? `Net ${m.payment_term_days} days` : 'Not stated'} />
                <Metric label="Termination notice" value={m.notice_period_days ? `${m.notice_period_days} days` : 'Not stated'} />
                <Metric label="Early-termination fee" value={m.early_termination_fee || 'None stated'} tone={m.early_termination_fee ? 'text-red-700' : undefined} />
                <Metric label="Price escalation" value={m.price_escalation || 'None stated'} />
                <Metric label="Governing law" value={m.governing_law || 'Not specified'} tone={m.governing_law ? undefined : 'text-amber-700'} />
                <Metric label="Contract value" value={m.contract_value || 'Not specified'} />
              </div>
              <p className="mt-3 text-[11px] text-slate-400">
                Statuses and figures above are calculated by the rules engine, not by the model. Renewal deadline = expiry − notice period.
              </p>
            </SectionCard>

            <SectionCard title="Deadlines from this contract" icon={CalendarClock}>
              {detail.deadlines.length === 0 ? (
                <p className="text-sm text-slate-500">No dated deadlines were found.</p>
              ) : (
                <div className="space-y-2">
                  {detail.deadlines.map((d) => (
                    <DeadlineRow key={d.key} item={d} />
                  ))}
                </div>
              )}
              <p className="mt-3 text-[11px] text-slate-400">Relative due rules (e.g. “within 10 days after each quarter”) are never turned into invented dates.</p>
            </SectionCard>
          </div>

          <div className="space-y-5">
            <SectionCard title="Parties" icon={Users}>
              {detail.parties.length === 0 ? (
                <p className="text-sm text-slate-500">No parties extracted.</p>
              ) : (
                <div className="space-y-3">
                  {detail.parties.map((p) => (
                    <div key={p.id} className="rounded-lg border border-slate-100 p-3">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-slate-800">{p.name}</span>
                        <Badge tone={p.verified ? 'emerald' : 'amber'}>{p.role || 'Party'}</Badge>
                      </div>
                      <div className="mt-2">
                        <Evidence quote={p.source_quote} page={p.page} compact />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </SectionCard>

            {run && (
              <SectionCard title="Agent run" icon={History} action={<StatusPill status={run.status} />}>
                <ol className="space-y-2.5">
                  {(run.steps || []).map((s, i) => (
                    <li key={i} className="flex items-start gap-2.5 text-sm">
                      {s.status === 'done' ? (
                        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                      ) : s.status === 'failed' ? (
                        <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-500" />
                      ) : (
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
                      )}
                      <div>
                        <div className="font-medium text-slate-700">{s.label}</div>
                        {s.detail && <div className="text-xs text-slate-500">{s.detail}</div>}
                      </div>
                    </li>
                  ))}
                </ol>
              </SectionCard>
            )}
          </div>
        </div>
      )}

      {/* ---------- FIELDS ---------- */}
      {tab === 'fields' && (
        <div className="space-y-4">
          <Alert tone="amber" title="How to read this">
            <p className="text-xs leading-relaxed">
              <b>Verified</b> means plain code located the quote verbatim on the stated page. <b>Needs review</b> means the quote was paraphrased, on another page, or missing — a human must check it. <b>Refused</b> means the quote was not found in the source, so the claim is not shown as a fact. <b>Not specified</b> means the document does not state it.
            </p>
          </Alert>
          <div className="grid gap-4 md:grid-cols-2">
            {detail.fields.map((f) => {
              const refused = f.review_status === 'refused'
              const missing = f.review_status === 'not_specified'
              const needs = f.review_status === 'needs_review'
              return (
                <Card key={f.id} className={`p-4 ${needs ? 'border-amber-300' : refused ? 'border-red-200' : ''}`}>
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">{f.label}</h3>
                    <StatusPill status={f.review_status} />
                  </div>
                  {refused ? (
                    <p className="mt-2 text-sm italic text-red-700">Claim refused — the supporting quote was not found in the source document.</p>
                  ) : missing ? (
                    <p className="mt-2 text-sm italic text-slate-400">Not specified in the document</p>
                  ) : (
                    <p className={`mt-2 text-sm leading-relaxed ${needs ? 'text-amber-900' : 'font-medium text-slate-800'}`}>{f.value}</p>
                  )}
                  {f.source_quote && (
                    <div className="mt-3">
                      <Evidence quote={f.source_quote} page={f.page} section={f.section} compact />
                    </div>
                  )}
                  {f.note && <p className="mt-2 text-[11px] text-slate-500">{f.note}</p>}
                </Card>
              )
            })}
          </div>
        </div>
      )}

      {/* ---------- OBLIGATIONS ---------- */}
      {tab === 'obligations' && (
        <div className="space-y-3">
          {detail.obligations.length === 0 ? (
            <p className="text-sm text-slate-500">No obligations were extracted.</p>
          ) : (
            detail.obligations.map((o) => (
              <Card key={o.id} className="p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <h3 className="text-sm font-semibold text-slate-900">{o.title}</h3>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                      <Badge tone="indigo">Responsible: {o.responsible_party || 'not identified'}</Badge>
                      {o.beneficiary && <Badge tone="slate">For: {o.beneficiary}</Badge>}
                      {o.frequency && <Badge tone="slate">{o.frequency}</Badge>}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusPill status={o.review_status} />
                    <StatusPill status={o.status} />
                  </div>
                </div>
                <div className="mit-1 mt-2 text-xs text-slate-600">
                  {o.due_date ? (
                    <span>
                      Explicit due date: <span className="font-medium text-slate-800">{formatDate(o.due_date)}</span>
                      {o.days_until !== null && o.days_until !== undefined && <span> ({daysLabel(o.days_until)})</span>}
                    </span>
                  ) : o.due_rule ? (
                    <span>
                      Timing rule: <span className="font-medium text-slate-800">{o.due_rule}</span>
                    </span>
                  ) : (
                    <span className="italic text-slate-400">No timing or deadline stated</span>
                  )}
                </div>
                {o.source_quote && (
                  <div className="mt-2.5">
                    <Evidence quote={o.source_quote} page={o.page} section={o.section} compact />
                  </div>
                )}
                {o.note && <p className="mt-2 text-[11px] text-amber-700">{o.note}</p>}
              </Card>
            ))
          )}
        </div>
      )}

      {/* ---------- RISKS ---------- */}
      {tab === 'risks' && (
        <div className="space-y-3">
          {detail.risks.length === 0 ? (
            <p className="text-sm text-slate-500">No risk flags. The deterministic rules engine found nothing that needs attention.</p>
          ) : (
            <>
              <p className="text-xs text-slate-500">
                Each flag comes from a deterministic rule in code (not from the model). Explanations are plain text. Human judgement decides what happens next.
              </p>
              {detail.risks.map((r) => (
                <Card key={r.id} className="p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone={severityTone(r.severity)}>{r.severity} severity</Badge>
                      <span className="font-mono text-[11px] text-slate-400">{r.rule_id}</span>
                      <h3 className="w-full text-sm font-semibold text-slate-900 sm:w-auto">{r.title}</h3>
                    </div>
                    <StatusPill status={r.review_status} />
                  </div>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">{r.explanation}</p>
                  {r.source_quote && (
                    <div className="mt-2.5">
                      <Evidence quote={r.source_quote} page={r.page} compact />
                    </div>
                  )}
                  {r.suggested_question && <p className="mt-2 text-xs italic text-slate-500">Question for the reviewer: {r.suggested_question}</p>}
                </Card>
              ))}
            </>
          )}
        </div>
      )}

      {/* ---------- VERIFIER LOG ---------- */}
      {tab === 'verifier' && (
        <div className="space-y-4">
          <div className="grid grid-cols-3 gap-3">
            <Card className="p-4">
              <div className="text-xs font-medium uppercase tracking-wide text-slate-500">Verified</div>
              <div className="mt-1 text-2xl font-semibold text-emerald-600">{logCounts.verified}</div>
            </Card>
            <Card className="p-4">
              <div className="text-xs font-medium uppercase tracking-wide text-slate-500">Downgraded</div>
              <div className="mt-1 text-2xl font-semibold text-amber-600">{logCounts.needs_review}</div>
            </Card>
            <Card className="p-4">
              <div className="text-xs font-medium uppercase tracking-wide text-slate-500">Refused</div>
              <div className="mt-1 text-2xl font-semibold text-red-600">{logCounts.refused}</div>
            </Card>
          </div>
          <Alert tone="amber" title="What this log shows">
            <p className="text-xs leading-relaxed">
              The deterministic verifier located {logs.length} claim(s) in the source text for this contract. It normalises whitespace and case, then searches for each quote page by page. No model call happens here. {logCounts.refused} claim(s) could not be located and were refused.
            </p>
          </Alert>
          <Card className="overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Result</th>
                    <th className="px-4 py-2.5 font-medium">Item</th>
                    <th className="px-4 py-2.5 font-medium">Pages</th>
                    <th className="px-4 py-2.5 font-medium">Match</th>
                    <th className="px-4 py-2.5 font-medium">Note</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {logs.map((l) => (
                    <tr key={l.id} className="align-top">
                      <td className="px-4 py-2.5">
                        <StatusPill status={l.status} />
                      </td>
                      <td className="px-4 py-2.5">
                        <div className="font-medium text-slate-700">{l.item_label}</div>
                        <div className="mt-0.5 max-w-md truncate text-xs text-slate-400" title={l.quote}>
                          {l.quote}
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-4 py-2.5 text-xs text-slate-500">
                        claimed p.{l.claimed_page || '—'} → found p.{l.found_page || '—'}
                      </td>
                      <td className="px-4 py-2.5 text-xs text-slate-600">{l.similarity}%</td>
                      <td className="px-4 py-2.5 text-xs text-slate-500">{l.note}</td>
                    </tr>
                  ))}
                  {logs.length === 0 && (
                    <tr>
                      <td colSpan={5} className="px-4 py-8 text-center text-sm text-slate-500">
                        No verifier entries yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {/* ---------- SOURCE PAGES ---------- */}
      {tab === 'pages' && (
        <div className="space-y-4">
          {(detail.pages || []).map((text, i) => (
            <Card key={i} className="overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-4 py-2">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Page {i + 1}</span>
                <span className="text-[11px] text-slate-400">Extracted source text</span>
              </div>
              <pre className="thin-scroll max-h-96 overflow-auto whitespace-pre-wrap px-4 py-3 font-mono text-[12px] leading-relaxed text-slate-700">{text}</pre>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
