import { useEffect, useState } from 'react'
import { BadgeCheck, Play, RefreshCw } from 'lucide-react'
import { api } from '../api'
import { Badge, Button, Card, EmptyState, ErrorBanner, PageHeader, PageLoader } from '../components/ui'

export default function TrustEval() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = () =>
    api
      .get('/eval/latest')
      .then((d) => {
        setData(d)
        setError('')
      })
      .catch((e) => setError(e.message))

  useEffect(() => {
    load()
  }, [])

  const run = async () => {
    setBusy(true)
    setError('')
    try {
      const r = await api.post('/eval/run')
      setData(r)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  if (!data && !error) return <PageLoader label="Loading evaluation…" />

  const available = data && data.available

  return (
    <div className="space-y-5">
      <PageHeader
        title="Trust & evaluation"
        subtitle="Deterministic evidence verification (D1) and quantified evaluation (D5). The verifier and rules engine make no model calls."
        actions={
          <Button onClick={run} disabled={busy}>
            <RefreshCw className={`h-4 w-4 ${busy ? 'animate-spin' : ''}`} />
            {busy ? 'Running…' : 'Run evaluation'}
          </Button>
        }
      />
      <ErrorBanner message={error} />

      {!available ? (
        <EmptyState icon={BadgeCheck} title="No evaluation results yet" text="Run the evaluation harness to generate metrics.">
          <Button onClick={run} disabled={busy}>Run evaluation</Button>
        </EmptyState>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            <MetricCard label="Checks" value={`${data.checks_passed}/${data.checks_total}`} sub={`${(data.check_accuracy * 100).toFixed(1)}% accuracy`} tone="emerald" />
            <MetricCard label="Documents" value={data.documents} sub={(data.providers_used || []).join(', ')} />
            <MetricCard label="Claims verified" value={`${data.claims_verified}/${data.claims_total}`} sub={`${data.claims_refused} refused · ${data.claims_needs_review} downgraded`} tone="indigo" />
            <MetricCard label="Seconds / doc" value={data.seconds_per_document.toFixed(3)} sub={`${data.total_seconds.toFixed(3)}s total`} />
          </div>

          <div className="grid gap-4 md:grid-cols-3">
            {['fields', 'parties', 'obligations'].map((k) => {
              const m = data[k] || {}
              return (
                <Card key={k} className="p-5">
                  <h3 className="text-sm font-semibold text-slate-800 capitalize">{k}</h3>
                  <div className="mt-3 grid grid-cols-3 gap-2 text-center">
                    <div>
                      <div className="text-[11px] uppercase tracking-wide text-slate-500">Precision</div>
                      <div className="mt-1 text-lg font-semibold text-slate-900">{(m.precision || 0).toFixed(3)}</div>
                    </div>
                    <div>
                      <div className="text-[11px] uppercase tracking-wide text-slate-500">Recall</div>
                      <div className="mt-1 text-lg font-semibold text-slate-900">{(m.recall || 0).toFixed(3)}</div>
                    </div>
                    <div>
                      <div className="text-[11px] uppercase tracking-wide text-slate-500">F1</div>
                      <div className="mt-1 text-lg font-semibold text-indigo-600">{(m.f1 || 0).toFixed(3)}</div>
                    </div>
                  </div>
                  <div className="mt-3 text-[11px] text-slate-400">
                    TP {m.tp} · predicted {m.predicted} · expected {m.expected}
                  </div>
                </Card>
              )
            })}
          </div>

          {/* Verifier self-test */}
          {data.verifier_self_test && (
            <Card className="p-5">
              <h3 className="text-sm font-semibold text-slate-800">
                Verifier self-test — {data.verifier_self_test.passed}/{data.verifier_self_test.total} passed
              </h3>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full min-w-[600px] text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-3 py-2 font-medium">Case</th>
                      <th className="px-3 py-2 font-medium">Expected</th>
                      <th className="px-3 py-2 font-medium">Got</th>
                      <th className="px-3 py-2 font-medium">Result</th>
                      <th className="px-3 py-2 font-medium">Note</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(data.verifier_self_test.cases || []).map((c, i) => (
                      <tr key={i}>
                        <td className="px-3 py-2 text-slate-700">{c.case}</td>
                        <td className="px-3 py-2"><Badge tone="slate">{c.expected}</Badge></td>
                        <td className="px-3 py-2"><Badge tone="slate">{c.got}</Badge></td>
                        <td className="px-3 py-2">
                          <Badge tone={c.passed ? 'emerald' : 'red'}>{c.passed ? 'Pass' : 'Fail'}</Badge>
                        </td>
                        <td className="px-3 py-2 text-xs text-slate-500">{c.note}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}

          {/* Per contract */}
          {data.per_contract && data.per_contract.length > 0 && (
            <Card className="p-5">
              <h3 className="mb-3 text-sm font-semibold text-slate-800">Per-contract results</h3>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[640px] text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-3 py-2 font-medium">Contract</th>
                      <th className="px-3 py-2 font-medium">Checks</th>
                      <th className="px-3 py-2 font-medium">Obligations</th>
                      <th className="px-3 py-2 font-medium">Risk flags</th>
                      <th className="px-3 py-2 font-medium">Risk score</th>
                      <th className="px-3 py-2 font-medium">Seconds</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.per_contract.map((p, i) => (
                      <tr key={i}>
                        <td className="px-3 py-2 text-slate-700">{p.title} <span className="text-[11px] text-slate-400">({p.contract})</span></td>
                        <td className="px-3 py-2">{p.checks_passed}/{p.checks_total}</td>
                        <td className="px-3 py-2">{p.obligations}</td>
                        <td className="px-3 py-2">{p.risk_flags}</td>
                        <td className="px-3 py-2">{p.risk_score}</td>
                        <td className="px-3 py-2">{p.seconds.toFixed(3)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}

          {data.limitations && data.limitations.length > 0 && (
            <Card className="p-5">
              <h3 className="mb-2 text-sm font-semibold text-slate-800">Limitations</h3>
              <ul className="list-disc space-y-1 pl-5 text-xs text-slate-600">
                {data.limitations.map((l, i) => (
                  <li key={i}>{l}</li>
                ))}
              </ul>
            </Card>
          )}

          <div className="text-[11px] text-slate-400">
            Generated at {data.generated_at}. Verifier thresholds: similarity ≥ 0.96 verified, ≥ 0.68 needs review, otherwise refused. A quote found on a different page becomes needs review.
          </div>
        </>
      )}
    </div>
  )
}

function MetricCard({ label, value, sub, tone }) {
  const color = tone === 'emerald' ? 'text-emerald-600' : tone === 'indigo' ? 'text-indigo-600' : 'text-slate-900'
  return (
    <Card className="p-4">
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className={`mt-1 text-2xl font-semibold tracking-tight ${color}`}>{value}</div>
      {sub && <div className="mt-0.5 text-xs text-slate-500">{sub}</div>}
    </Card>
  )
}
EOF