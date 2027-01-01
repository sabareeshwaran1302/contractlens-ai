import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { MessageSquareText, Send } from 'lucide-react'
import { api } from '../api'
import { Badge, Button, Card, EmptyState, ErrorBanner, Evidence, PageHeader, PageLoader, StatusPill } from '../components/ui'
import { formatDate, formatDateTime } from '../utils'

export default function Assistant() {
  const [searchParams] = useSearchParams()
  const [contracts, setContracts] = useState([])
  const [contractId, setContractId] = useState(searchParams.get('contract') || '')
  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api
      .get('/contracts')
      .then((d) => setContracts(d.items || []))
      .catch(() => {})
  }, [])

  const loadHistory = () => {
    const path = contractId ? `/assistant/history?contract_id=${contractId}` : '/assistant/history'
    api
      .get(path)
      .then((d) => setMessages((d.items || []).slice().reverse()))
      .catch(() => {})
  }

  useEffect(() => {
    loadHistory()
  }, [contractId])

  const ask = async (e) => {
    if (e) e.preventDefault()
    if (!question.trim() || busy) return
    setBusy(true)
    setError('')
    const q = question.trim()
    setQuestion('')
    try {
      const r = await api.post('/assistant/ask', {
        question: q,
        contract_id: contractId ? Number(contractId) : null,
      })
      setMessages((m) => [
        ...m,
        { id: Date.now(), question: q, answer: r.answer, citations: r.citations, grounded: r.grounded, not_found: r.not_found, provider: r.provider, created_at: new Date().toISOString() },
      ])
    } catch (e) {
      setError(e.message)
      setQuestion(q)
    } finally {
      setBusy(false)
    }
  }

  const analyzed = contracts.filter((c) => c.analysis_status === 'done' || c.analysis_status === 'paused')

  return (
    <div className="space-y-5">
      <PageHeader
        title="AI assistant"
        subtitle="Ask questions about your contracts. Answers are grounded in retrieved passages and every citation is verified by the deterministic verifier. When no LLM key is configured, a deterministic extractive answerer runs instead."
      />
      <ErrorBanner message={error} />

      <Card className="p-4">
        <div className="flex flex-wrap items-center gap-3">
          <label className="text-xs font-medium text-slate-600">Scope</label>
          <select
            value={contractId}
            onChange={(e) => setContractId(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
          >
            <option value="">All analyzed contracts (portfolio)</option>
            {analyzed.map((c) => (
              <option key={c.id} value={c.id}>{c.title} — {c.version_label}</option>
            ))}
          </select>
          <span className="text-xs text-slate-400">{messages.length} message(s) in history</span>
        </div>
      </Card>

      <Card className="flex h-[60vh] flex-col overflow-hidden">
        <div className="thin-scroll flex-1 space-y-4 overflow-y-auto p-5">
          {messages.length === 0 ? (
            <EmptyState
              icon={MessageSquareText}
              title="No questions yet"
              text="Try: “What is the termination notice period?”, “What are Acme's obligations?”, “Is there an early termination fee?”"
            />
          ) : (
            messages.map((m) => (
              <div key={m.id} className="space-y-2">
                <div className="ml-auto max-w-[85%] rounded-2xl bg-indigo-600 px-4 py-2.5 text-sm text-white">
                  {m.question}
                </div>
                <div className="max-w-[90%] rounded-2xl border border-slate-200 bg-white px-4 py-3">
                  <div className="mb-1 flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                    <StatusPill status={m.not_found ? 'needs_review' : (m.grounded ? 'verified' : 'slate')} label={m.not_found ? 'Not specified' : m.grounded ? 'Grounded' : 'Ungrounded'} />
                    <span>{m.provider || 'deterministic'}</span>
                    <span>·</span>
                    <span>{formatDateTime(m.created_at)}</span>
                  </div>
                  <p className="text-sm leading-relaxed text-slate-800">{m.answer}</p>
                  {m.citations && m.citations.length > 0 && (
                    <div className="mt-3 space-y-2">
                      {m.citations.map((c, i) => (
                        <Evidence key={i} quote={c.quote} page={c.page} section={c.section} compact />
                      ))}
                      <div className="text-[11px] text-slate-400">
                        Citations verified against source text. {m.citations.filter((c) => c.verified).length}/{m.citations.length} verified.
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ))
          )}
          {busy && (
            <div className="flex items-center gap-2 text-sm text-slate-500">
              <span className="h-4 w-4 rounded-full border-2 border-slate-200 border-t-indigo-500 animate-spin" />
              Thinking…
            </div>
          )}
        </div>
        <form onSubmit={ask} className="border-t border-slate-200 bg-slate-50/60 p-3">
          <div className="flex items-end gap-2">
            <textarea
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  ask()
                }
              }}
              rows={2}
              placeholder="Ask about the contract… (Enter to send, Shift+Enter for newline)"
              className="flex-1 resize-none rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"
            />
            <Button type="submit" disabled={busy || !question.trim()}>
              <Send className="h-4 w-4" /> Send
            </Button>
          </div>
        </form>
      </Card>
    </div>
  )
}
EOF