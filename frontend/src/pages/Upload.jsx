import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertTriangle, FileText, ScanSearch, ShieldCheck, Sparkles, UploadCloud, X } from 'lucide-react'
import { api } from '../api'
import { Button, Card, ErrorBanner, PageHeader } from '../components/ui'

const STEPS = [
  { icon: ScanSearch, title: 'Parse', text: 'Extract text from every page. Page numbers are kept so every quote points back to its source.' },
  { icon: Sparkles, title: 'Extract', text: 'The model (or the offline deterministic extractor) proposes fields, parties and obligations with quotes.' },
  { icon: ShieldCheck, title: 'Verify', text: 'Plain Python locates every quote in the source. Unlocatable claims are refused. Paraphrased quotes are downgraded.' },
  { icon: AlertTriangle, title: 'Decide', text: 'Deterministic rules compute risk flags and statuses. High-severity items pause the run for your decision.' },
]

export default function Upload() {
  const [dragging, setDragging] = useState(false)
  const [file, setFile] = useState(null)
  const [family, setFamily] = useState('')
  const [versionLabel, setVersionLabel] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const inputRef = useRef(null)
  const navigate = useNavigate()

  const pick = (f) => {
    setError('')
    if (!f) return
    if (!f.name.toLowerCase().endsWith('.pdf')) {
      setError('Only PDF files are supported. Please choose a .pdf file.')
      return
    }
    if (f.size === 0) {
      setError('The file is empty.')
      return
    }
    if (f.size > 15 * 1024 * 1024) {
      setError('The file is larger than 15 MB.')
      return
    }
    setFile(f)
  }

  const onDrop = (e) => {
    e.preventDefault()
    setDragging(false)
    pick(e.dataTransfer.files && e.dataTransfer.files[0])
  }

  const submit = async () => {
    if (!file || busy) return
    setBusy(true)
    setError('')
    try {
      const fd = new FormData()
      fd.append('file', file)
      fd.append('family', family)
      fd.append('version_label', versionLabel)
      const res = await api.upload(fd)
      if (res.duplicate) {
        navigate(`/contracts/${res.contract_id}`)
        return
      }
      await api.post(`/contracts/${res.contract_id}/analyze`)
      navigate(`/contracts/${res.contract_id}`)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        title="Upload a contract"
        subtitle="Drop a text-based PDF contract. ContractLens parses, extracts, verifies and pauses for you when a high-severity item needs a human decision."
      />
      <ErrorBanner message={error} />

      <Card className="mt-4 p-5">
        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          onClick={() => inputRef.current && inputRef.current.click()}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-14 text-center transition ${
            dragging ? 'border-indigo-400 bg-indigo-50' : 'border-slate-300 bg-slate-50/50 hover:border-indigo-300 hover:bg-indigo-50/40'
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept="application/pdf,.pdf"
            className="hidden"
            onChange={(e) => pick(e.target.files && e.target.files[0])}
          />
          <div className="mb-3 rounded-full bg-indigo-100 p-3 text-indigo-600">
            <UploadCloud className="h-6 w-6" />
          </div>
          {file ? (
            <div className="flex items-center gap-2 text-sm font-medium text-slate-800">
              <FileText className="h-4 w-4 text-indigo-500" />
              {file.name}
              <span className="text-slate-400">({(file.size / 1024).toFixed(0)} KB)</span>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation()
                  setFile(null)
                }}
                className="ml-1 rounded-full p-1 text-slate-400 hover:bg-slate-200 hover:text-slate-600"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <>
              <div className="text-sm font-medium text-slate-700">Drag and drop a PDF here, or click to choose a file</div>
              <div className="mt-1 text-xs text-slate-500">Text-based PDF · up to 15 MB · up to 60 pages</div>
            </>
          )}
        </div>

        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">Contract family (optional)</label>
            <input
              value={family}
              onChange={(e) => setFamily(e.target.value)}
              placeholder="e.g. SaaS Master Services Agreement"
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"
            />
            <p className="mt-1 text-[11px] text-slate-400">Group versions of the same contract under one family name.</p>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">Version label (optional)</label>
            <input
              value={versionLabel}
              onChange={(e) => setVersionLabel(e.target.value)}
              placeholder="e.g. v2, Version B"
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"
            />
            <p className="mt-1 text-[11px] text-slate-400">Used when you compare two versions of a contract.</p>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-slate-500">
            Duplicate files are detected by content hash, so the same PDF is never analyzed twice.
          </p>
          <Button onClick={submit} disabled={!file || busy}>
            <UploadCloud className="h-4 w-4" />
            {busy ? 'Uploading…' : 'Upload & analyze'}
          </Button>
        </div>
      </Card>

      <div className="mt-6 grid gap-3 sm:grid-cols-2">
        {STEPS.map((s, i) => {
          const Icon = s.icon
          return (
            <Card key={s.title} className="flex gap-3 p-4">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                <Icon className="h-4 w-4" />
              </div>
              <div>
                <div className="text-sm font-semibold text-slate-800">
                  {i + 1}. {s.title}
                </div>
                <p className="mt-0.5 text-xs leading-relaxed text-slate-500">{s.text}</p>
              </div>
            </Card>
          )
        })}
      </div>

      <div className="mt-6 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs leading-relaxed text-slate-600">
        <span className="font-semibold text-slate-700">Limits and honesty:</span> scanned PDFs without a text layer are not supported (OCR is out of scope). Only synthetic sample contracts are included —
        never upload real confidential contracts to a public demo. The extracted analysis is decision support, not legal advice.
      </div>
    </div>
  )
}
