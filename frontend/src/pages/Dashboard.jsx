import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  BadgeCheck,
  CalendarClock,
  CheckCircle2,
  FileText,
  ListChecks,
  ShieldAlert,
  UploadCloud,
  Sparkles,
  Activity,
} from 'lucide-react'
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts'
import { api } from '../api'
import {
  Alert,
  Button,
  Card,
  DeadlineRow,
  EmptyState,
  ErrorBanner,
  PageHeader,
  PageLoader,
  RiskMeter,
  SectionCard,
  StatusPill,
} from '../components/ui'
import { formatDate, timeAgo } from '../utils'

const KPI_STYLES = {
  default: 'text-slate-900',
  danger: 'text-red-600',
  warning: 'text-amber-600',
  good: 'text-emerald-600',
  info: 'text-indigo-600',
}

function Kpi({ icon: Icon, label, value, sub, tone = 'default' }) {
  return (
    <Card className="p-4">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</span>
        <Icon className="h-4 w-4 text-slate-400" />
      </div>
      <div className={`mt-2 text-2xl font-semibold tracking-tight ${KPI_STYLES[tone] || KPI_STYLES.default}`}>{value}</div>
      {sub && <div className="mt-0.5 text-xs text-slate-500">{sub}</div>}
    </Card>
  )
}

const INSIGHT_STYLES = {
  danger: 'border-red-200 bg-red-50 text-red-800',
  warning: 'border-amber-200 bg-amber-50 text-amber-900',
  info: 'border-slate-200 bg-white text-slate-700',
  success: 'border-emerald-200 bg-emerald-50 text-emerald-800',
}

export default function Dashboard() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [seeding, setSeeding] = useState(false)
  const navigate = useNavigate()

  const load = () =>
    api
      .get('/dashboard')
      .then((d) => {
        setData(d)
        setError('')
      })
      .catch((e) => setError(e.message))

  useEffect(() => {
    load()
  }, [])

  const seed = async () => {
    setSeeding(true)
    setError('')
    try {
      await api.post('/demo/seed')
      await load()
    } catch (e) {
      setError(e.message)
    } finally {
      setSeeding(false)
    }
  }

  if (error && !data) return <ErrorBanner message={error} />
  if (!data) return <PageLoader label="Loading dashboard…" />

  const { kpis, risk_breakdown: risk, insights, paused_runs: paused, upcoming_deadlines: deadlines, recent_contracts: recent, recent_activity: activity, timeline_months: months } = data

  const chartData = (months || []).map((m) => ({
    name: formatDate(`${m.month}-01`).replace(/\s\d{4}$/, (y) => ` ${y.trim().slice(2)}`),
    onTrack: m.count - m.overdue,
    overdue: m.overdue,
  }))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Contract overview"
        subtitle="Understand every clause. Track every obligation. Never miss a commitment. Every number below is computed from stored, verified data."
        actions={
          <>
            <Button variant="secondary" onClick={seed} disabled={seeding}>
              <Sparkles className="h-4 w-4" />
              {seeding ? 'Loading samples…' : 'Load sample contracts'}
            </Button>
            <Button onClick={() => navigate('/upload')}>
              <UploadCloud className="h-4 w-4" />
              Upload contract
            </Button>
          </>
        }
      />

      <ErrorBanner message={error} />

      {kpis.total_contracts === 0 ? (
        <EmptyState
          icon={FileText}
          title="No contracts yet"
          text="Load the three synthetic sample contracts (plus Version B of the SaaS MSA) to explore the full workflow, or upload your own text-based PDF."
        >
          <Button onClick={seed} disabled={seeding}>
            <Sparkles className="h-4 w-4" />
            {seeding ? 'Loading…' : 'Load sample contracts'}
          </Button>
          <Button variant="secondary" onClick={() => navigate('/upload')}>
            <UploadCloud className="h-4 w-4" /> Upload a PDF
          </Button>
        </EmptyState>
      ) : (
        <>
          {paused.length > 0 && (
            <Alert tone="amber" title={`${paused.length} analysis run${paused.length === 1 ? ' is' : 's are'} paused at the human decision gate`}>
              <p className="mt-0.5 text-amber-900/80">
                High-severity risk flags do not enter the register until a person decides. Open a contract to confirm or reject:
              </p>
              <div className="mt-2 flex flex-wrap gap-2">
                {paused.map((p) => (
                  <Link key={p.run_id} to={`/contracts/${p.contract_id}`} className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1 text-xs font-medium text-amber-900 ring-1 ring-inset ring-amber-300 hover:bg-amber-100">
                    <ShieldAlert className="h-3.5 w-3.5" /> {p.contract_label}
                    <ArrowRight className="h-3 w-3" />
                  </Link>
                ))}
              </div>
            </Alert>
          )}

          <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
            <Kpi icon={FileText} label="Contracts" value={kpis.total_contracts} sub={`${kpis.analyzed_contracts} analyzed`} />
            <Kpi icon={CheckCircle2} label="Active" value={kpis.active_contracts} sub={`${kpis.expiring_soon} expire within 60 days`} />
            <Kpi icon={CalendarClock} label="Overdue deadlines" value={kpis.overdue_deadlines} sub={`${kpis.due_soon_deadlines} due within 30 days`} tone={kpis.overdue_deadlines > 0 ? 'danger' : 'good'} />
            <Kpi icon={ListChecks} label="Open obligations" value={kpis.open_obligations} sub={`${kpis.completed_obligations} completed`} />
            <Kpi icon={ShieldAlert} label="Review items" value={kpis.review_items} sub={`${kpis.paused_runs} paused run${kpis.paused_runs === 1 ? '' : 's'}`} tone={kpis.review_items > 0 ? 'warning' : 'good'} />
            <Kpi icon={BadgeCheck} label="Claims verified" value={kpis.claims_verified} sub={`${kpis.claims_refused} refused · ${kpis.claims_needs_review} downgraded`} tone="info" />
          </div>

          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {insights.map((ins, i) => (
              <div key={i} className={`rounded-xl border px-4 py-3 ${INSIGHT_STYLES[ins.tone] || INSIGHT_STYLES.info}`}>
                <div className="text-sm font-semibold">{ins.title}</div>
                <div className="mt-1 text-xs leading-relaxed opacity-80">{ins.detail}</div>
              </div>
            ))}
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <SectionCard
              className="lg:col-span-2"
              title="Upcoming deadlines"
              icon={CalendarClock}
              action={
                <Link to="/timeline" className="text-xs font-medium text-indigo-600 hover:underline">
                  Open timeline
                </Link>
              }
            >
              {deadlines.length === 0 ? (
                <p className="text-sm text-slate-500">No deadlines extracted yet.</p>
              ) : (
                <div className="grid gap-2 sm:grid-cols-2">
                  {deadlines.map((d) => (
                    <DeadlineRow key={d.key} item={d} />
                  ))}
                </div>
              )}
            </SectionCard>

            <SectionCard title="Deadline load by month" icon={Activity}>
              {chartData.length === 0 ? (
                <p className="text-sm text-slate-500">No dated deadlines to chart.</p>
              ) : (
                <div className="h-52">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData} margin={{ top: 4, right: 4, left: -24, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                      <Tooltip wrapperStyle={{ fontSize: 12 }} />
                      <Bar dataKey="onTrack" name="Tracked" stackId="a" fill="#6366f1" radius={[0, 0, 0, 0]} />
                      <Bar dataKey="overdue" name="Overdue" stackId="a" fill="#ef4444" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
              <div className="mt-3 flex items-center gap-4 text-[11px] text-slate-500">
                <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-sm bg-indigo-500" /> Tracked</span>
                <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-sm bg-red-500" /> Overdue</span>
              </div>
              <div className="mt-4 space-y-2 border-t border-slate-100 pt-4">
                {['High', 'Medium', 'Low'].map((k) => (
                  <div key={k} className="flex items-center gap-2 text-xs">
                    <span className="w-14 text-slate-500">{k}</span>
                    <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-100">
                      <div
                        className={`h-full ${k === 'High' ? 'bg-red-500' : k === 'Medium' ? 'bg-amber-500' : 'bg-slate-400'}`}
                        style={{ width: `${Math.min(100, (risk[k] || 0) * 20)}%` }}
                      />
                    </div>
                    <span className="w-6 text-right font-medium text-slate-700">{risk[k] || 0}</span>
                  </div>
                ))}
                <div className="pt-1 text-[11px] text-slate-400">Active risk flags by severity (computed in code)</div>
              </div>
            </SectionCard>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <SectionCard
              title="Recent contracts"
              icon={FileText}
              action={
                <Link to="/contracts" className="text-xs font-medium text-indigo-600 hover:underline">
                  All contracts
                </Link>
              }
            >
              <div className="space-y-2">
                {recent.map((c) => (
                  <Link key={c.id} to={`/contracts/${c.id}`} className="flex items-center justify-between gap-3 rounded-lg border border-slate-100 px-3 py-2.5 hover:border-indigo-200 hover:bg-indigo-50/40">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="truncate text-sm font-medium text-slate-800">{c.title}</span>
                        {c.version_label && <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-500">{c.version_label}</span>}
                      </div>
                      <div className="mt-0.5 text-xs text-slate-500">
                        {c.category} · {c.obligations_count} obligations
                        {c.next_deadline && (
                          <span> · next: {formatDate(c.next_deadline.date)}</span>
                        )}
                      </div>
                    </div>
                    <div className="flex shrink-0 flex-col items-end gap-1">
                      <StatusPill status={c.analysis_status} />
                      <RiskMeter score={c.risk_score} level={c.risk_level} />
                    </div>
                  </Link>
                ))}
              </div>
            </SectionCard>

            <SectionCard title="Recent activity" icon={Activity}>
              {activity.length === 0 ? (
                <p className="text-sm text-slate-500">No activity recorded yet.</p>
              ) : (
                <ol className="space-y-3">
                  {activity.map((e) => (
                    <li key={e.id} className="flex gap-3 text-sm">
                      <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${e.actor === 'human' ? 'bg-indigo-500' : 'bg-slate-300'}`} />
                      <div className="min-w-0">
                        <div className="text-slate-700">
                          <span className="font-medium">{e.action.replace(/_/g, ' ')}</span>
                          {e.contract_id && (
                            <Link to={`/contracts/${e.contract_id}`} className="ml-1 text-indigo-600 hover:underline">
                              · {e.entity_type} #{e.entity_id}
                            </Link>
                          )}
                        </div>
                        {e.detail && <div className="text-xs text-slate-500">{e.detail}</div>}
                        <div className="mt-0.5 flex items-center gap-2 text-[11px] text-slate-400">
                          <span className={`font-medium ${e.actor === 'human' ? 'text-indigo-500' : 'text-slate-500'}`}>{e.actor}</span>
                          <span>·</span>
                          <span>{timeAgo(e.created_at)}</span>
                        </div>
                      </div>
                    </li>
                  ))}
                </ol>
              )}
              <div className="mt-3 border-t border-slate-100 pt-3">
                <Link to="/audit" className="text-xs font-medium text-indigo-600 hover:underline">
                  Open full audit trail
                </Link>
              </div>
            </SectionCard>
          </div>
        </>
      )}
    </div>
  )
}
