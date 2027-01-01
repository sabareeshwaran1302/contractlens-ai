import { AlertTriangle, CheckCircle2, Inbox, Loader2, Quote, ShieldAlert, XCircle } from 'lucide-react'
import { daysLabel, formatDate, riskTone, titleCase } from '../utils'

export const TONES = {
  emerald: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  amber: 'bg-amber-50 text-amber-800 ring-amber-200',
  red: 'bg-red-50 text-red-700 ring-red-200',
  indigo: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  slate: 'bg-slate-100 text-slate-600 ring-slate-200',
  violet: 'bg-violet-50 text-violet-700 ring-violet-200',
  sky: 'bg-sky-50 text-sky-700 ring-sky-200',
}

export function Badge({ tone = 'slate', children, className = '' }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${TONES[tone] || TONES.slate} ${className}`}>
      {children}
    </span>
  )
}

const STATUS_LABELS = {
  auto: 'Verified',
  verified: 'Verified',
  approved: 'Approved by human',
  confirmed: 'Confirmed',
  rejected: 'Rejected',
  needs_review: 'Needs review',
  pending_human: 'Waiting for you',
  not_specified: 'Not specified',
  refused: 'Refused',
  done: 'Done',
  paused: 'Paused · needs decision',
  processing: 'Analyzing…',
  queued: 'Queued',
  failed: 'Failed',
  Overdue: 'Overdue',
  'Due soon': 'Due soon',
  Upcoming: 'Upcoming',
  Completed: 'Completed',
  Ongoing: 'Ongoing',
  'Needs review': 'Needs review',
  high: 'High',
  medium: 'Medium',
  low: 'Low',
}

export function statusLabel(status) {
  return STATUS_LABELS[status] || titleCase(status)
}

export function statusTone(status) {
  const s = String(status || '').toLowerCase()
  if (['verified', 'approved', 'confirmed', 'done', 'completed', 'auto', 'active'].includes(s)) return 'emerald'
  if (['paused', 'processing', 'needs review', 'needs_review', 'pending_human', 'due soon', 'queued', 'upcoming', 'medium'].includes(s)) return 'amber'
  if (['refused', 'rejected', 'failed', 'overdue', 'high'].includes(s)) return 'red'
  if (['low'].includes(s)) return 'sky'
  return 'slate'
}

export function StatusPill({ status, label, className = '' }) {
  const s = String(status || '').toLowerCase()
  const Icon = ['verified', 'approved', 'confirmed', 'done', 'completed', 'auto'].includes(s)
    ? CheckCircle2
    : ['refused', 'rejected', 'failed', 'overdue', 'high'].includes(s)
      ? XCircle
      : ['needs_review', 'pending_human', 'paused', 'due soon', 'processing'].includes(s)
        ? AlertTriangle
        : null
  return (
    <Badge tone={statusTone(status)} className={className}>
      {Icon && <Icon className="h-3 w-3" />}
      {label || statusLabel(status)}
    </Badge>
  )
}

export function Card({ children, className = '', ...props }) {
  return (
    <div className={`rounded-xl border border-slate-200 bg-white shadow-sm ${className}`} {...props}>
      {children}
    </div>
  )
}

export function Button({ children, variant = 'primary', className = '', type = 'button', ...props }) {
  const styles = {
    primary: 'bg-indigo-600 text-white hover:bg-indigo-700 disabled:bg-indigo-300',
    secondary: 'bg-white text-slate-700 ring-1 ring-inset ring-slate-200 hover:bg-slate-50 disabled:text-slate-400',
    danger: 'bg-red-600 text-white hover:bg-red-700 disabled:bg-red-300',
    success: 'bg-emerald-600 text-white hover:bg-emerald-700 disabled:bg-emerald-300',
    ghost: 'text-slate-600 hover:bg-slate-100',
  }
  return (
    <button type={type} className={`inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition disabled:cursor-not-allowed ${styles[variant] || styles.primary} ${className}`} {...props}>
      {children}
    </button>
  )
}

export function Spinner({ label }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm text-slate-500">
      <Loader2 className="h-4 w-4 animate-spin" />
      {label || 'Loading…'}
    </span>
  )
}

export function PageLoader({ label }) {
  return (
    <div className="flex h-64 items-center justify-center">
      <Spinner label={label} />
    </div>
  )
}

export function ErrorBanner({ message }) {
  if (!message) return null
  return (
    <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{message}</span>
    </div>
  )
}

export function EmptyState({ icon: Icon = Inbox, title, text, children }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white px-6 py-14 text-center">
      <div className="mb-3 rounded-full bg-slate-100 p-3 text-slate-500">
        <Icon className="h-6 w-6" />
      </div>
      <h3 className="text-base font-semibold text-slate-800">{title}</h3>
      {text && <p className="mt-1 max-w-md text-sm text-slate-500">{text}</p>}
      {children && <div className="mt-5 flex flex-wrap items-center justify-center gap-2">{children}</div>}
    </div>
  )
}

export function PageHeader({ title, subtitle, actions, children }) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 max-w-3xl text-sm text-slate-500">{subtitle}</p>}
        {children}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function Evidence({ quote, page, section, compact = false }) {
  if (!quote) return null
  return (
    <div className={`flex gap-2 rounded-lg border-l-2 border-indigo-300 bg-slate-50 ${compact ? 'px-2.5 py-1.5' : 'px-3 py-2'}`}>
      <Quote className="mt-0.5 h-3.5 w-3.5 shrink-0 text-indigo-400" />
      <div className="min-w-0">
        <p className={`${compact ? 'text-xs' : 'text-[13px]'} leading-relaxed text-slate-600`}>“{quote}”</p>
        {(page || section) && (
          <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
            {page && <span className="rounded bg-white px-1.5 py-0.5 font-medium text-slate-600 ring-1 ring-inset ring-slate-200">p. {page}</span>}
            {section && <span>{section}</span>}
          </div>
        )}
      </div>
    </div>
  )
}

export function RiskMeter({ score = 0, level }) {
  const tone = riskTone(level)
  const bar = { red: 'bg-red-500', amber: 'bg-amber-500', sky: 'bg-sky-500', emerald: 'bg-emerald-500' }[tone]
  return (
    <div className="flex items-center gap-2">
      <Badge tone={tone}>{level || 'None'} risk</Badge>
      <div className="h-1.5 w-20 overflow-hidden rounded-full bg-slate-200">
        <div className={`h-full ${bar}`} style={{ width: `${Math.min(100, score)}%` }} />
      </div>
      <span className="text-xs font-medium text-slate-500">{score}/100</span>
    </div>
  )
}

export function DeadlineRow({ item }) {
  return (
    <div className="flex items-start justify-between gap-3 rounded-lg border border-slate-100 px-3 py-2.5 hover:bg-slate-50">
      <div className="min-w-0">
        <div className="truncate text-sm font-medium text-slate-800">{item.title}</div>
        <div className="mt-0.5 text-xs text-slate-500">
          {formatDate(item.date)}
          {item.days_until !== null && item.days_until !== undefined && <span> · {daysLabel(item.days_until)}</span>}
          <span> · {item.kind}</span>
        </div>
      </div>
      <StatusPill status={item.status} />
    </div>
  )
}

export function SectionCard({ title, icon: Icon, action, children, className = '' }) {
  return (
    <Card className={className}>
      <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-5 py-3.5">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-800">
          {Icon && <Icon className="h-4 w-4 text-slate-400" />}
          {title}
        </h2>
        {action}
      </div>
      <div className="p-5">{children}</div>
    </Card>
  )
}

export function Alert({ tone = 'amber', title, children }) {
  const Icon = tone === 'red' ? ShieldAlert : AlertTriangle
  const styles = tone === 'red' ? 'border-red-200 bg-red-50 text-red-800' : 'border-amber-200 bg-amber-50 text-amber-900'
  return (
    <div className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${styles}`}>
      <Icon className="mt-0.5 h-5 w-5 shrink-0" />
      <div className="min-w-0 flex-1">
        {title && <div className="font-semibold">{title}</div>}
        {children}
      </div>
    </div>
  )
}
