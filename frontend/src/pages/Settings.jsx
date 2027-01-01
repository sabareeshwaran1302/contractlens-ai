import { useEffect, useState } from 'react'
import { AlertTriangle, Sparkles, Trash2 } from 'lucide-react'
import { api } from '../api'
import { Button, Card, ErrorBanner, PageHeader, PageLoader } from '../components/ui'

export default function Settings() {
  const [meta, setMeta] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')

  const load = () =>
    api
      .get('/meta')
      .then((d) => {
        setMeta(d)
        setError('')
      })
      .catch((e) => setError(e.message))

  useEffect(() => {
    load()
  }, [])

  const seed = async () => {
    setBusy('seed')
    try {
      await api.post('/demo/seed')
      await load()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
    }
  }

  const reset = async () => {
    if (!window.confirm('Delete ALL contracts, analysis, comparisons, chat history and audit events? This cannot be undone.')) return
    setBusy('reset')
    try {
      await api.post('/admin/reset')
      await load()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
    }
  }

  if (!meta && !error) return <PageLoader label="Loading settings…" />

  return (
    <div className="space-y-5">
      <PageHeader
        title="Settings"
        subtitle="Runtime configuration and data management. API keys are never stored in the browser; they live in backend/.env on the server."
      />
      <ErrorBanner message={error} />

      <Card className="p-5">
        <h2 className="text-sm font-semibold text-slate-800">Runtime</h2>
        <dl className="mt-3 grid gap-3 sm:grid-cols-2">
          <Row label="Version" value={meta && meta.version} />
          <Row label="Demo mode" value={meta && meta.demo_mode ? 'On' : 'Off'} />
          <Row label="LLM enabled" value={meta && meta.llm_enabled ? 'Yes' : 'No (offline mode)'} />
          <Row label="Active provider" value={meta && meta.provider_active} />
          <Row label="Providers available" value={meta && (meta.providers_available || []).join(' → ') || 'none'} />
          <Row label="Contracts in database" value={meta && meta.contracts} />
          <Row label="Evaluation results available" value={meta && (meta.eval_available ? 'Yes' : 'No')} />
          <Row label="Today (server)" value={meta && meta.today} />
        </dl>
        <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
          Providers are configured via <code className="rounded bg-white px-1">backend/.env</code>: GROQ_API_KEY, GEMINI_API_KEY, OPENAI_API_KEY, or OLLAMA_BASE_URL. The fallback chain is Groq → Gemini → OpenAI-compatible → Ollama → deterministic.
        </div>
      </Card>

      <Card className="p-5">
        <h2 className="text-sm font-semibold text-slate-800">Data</h2>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button variant="secondary" onClick={seed} disabled={busy === 'seed'}>
            <Sparkles className="h-4 w-4" /> {busy === 'seed' ? 'Loading…' : 'Load sample contracts'}
          </Button>
          <Button variant="danger" onClick={reset} disabled={busy === 'reset'}>
            <Trash2 className="h-4 w-4" /> {busy === 'reset' ? 'Resetting…' : 'Reset all data'}
          </Button>
        </div>
        <p className="mt-2 text-xs text-slate-500">
          Loading samples seeds the four synthetic contracts (MSA v1, MSA v2, Employment, NDA). Reset removes everything including uploaded files' records.
        </p>
      </Card>

      <Card className="border-amber-200 bg-amber-50/40 p-5">
        <div className="flex items-start gap-2">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div className="text-sm text-amber-900">
            <div className="font-semibold">Not legal advice</div>
            <p className="mt-0.5 text-xs leading-relaxed">
              ContractLens is a decision-support prototype. Every extracted fact links back to its source passage. Legal review stays with qualified professionals. Never upload real confidential contracts to a public demo — only synthetic samples are included.
            </p>
          </div>
        </div>
      </Card>
    </div>
  )
}

function Row({ label, value }) {
  return (
    <div className="rounded-lg border border-slate-100 bg-slate-50/60 px-3 py-2">
      <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-1 text-sm text-slate-800">{value ?? '—'}</dd>
    </div>
  )
}
EOF