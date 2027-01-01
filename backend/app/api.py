"""HTTP API for ContractLens."""
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from . import config
from .database import SessionLocal, get_db
from .models import (
    AnalysisCache,
    AnalysisRun,
    AuditEvent,
    ChatMessage,
    Comparison,
    Contract,
    ContractField,
    Obligation,
    Party,
    Risk,
    VerifierLog,
)
from .services import assistant_service, comparison_service, pipeline, serializers
from .services.dates import date_status, format_date
from .services.demo_seed import seed_demo
from .services.pdf_service import PdfError, extract_pages, sha256_bytes

router = APIRouter(prefix="/api")


# ---------------------------------------------------------------------------
# Request bodies
# ---------------------------------------------------------------------------
class DecisionIn(BaseModel):
    decision: str
    note: Optional[str] = ""


class ItemDecisionIn(BaseModel):
    decision: str
    note: Optional[str] = ""


class ObligationPatch(BaseModel):
    completed: Optional[bool] = None
    responsible_party: Optional[str] = None
    due_date: Optional[str] = None
    title: Optional[str] = None


class CompareIn(BaseModel):
    contract_a_id: int
    contract_b_id: int


class AskIn(BaseModel):
    question: str
    contract_id: Optional[int] = None


# ---------------------------------------------------------------------------
# Meta / settings
# ---------------------------------------------------------------------------
@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/meta")
def meta(db: Session = Depends(get_db)):
    providers = config.available_providers()
    return {
        "demo_mode": config.demo_mode(),
        "providers_available": providers,
        "provider_active": ("llm:" + providers[0]) if providers else "deterministic",
        "llm_enabled": bool(providers),
        "today": date.today().isoformat(),
        "version": "1.0.0",
        "contracts": db.query(Contract).count(),
        "eval_available": config.EVAL_RESULTS.exists(),
    }


@router.post("/admin/reset")
def reset_all(db: Session = Depends(get_db)):
    for model in (VerifierLog, AnalysisRun, Risk, Obligation, ContractField, Party, Comparison, ChatMessage, AuditEvent, Contract, AnalysisCache):
        db.query(model).delete(synchronize_session=False)
    db.commit()
    return {"ok": True}


@router.post("/demo/seed")
def demo_seed(db: Session = Depends(get_db)):
    ids = seed_demo(db)
    return {"seeded": len(ids), "contract_ids": ids}


# ---------------------------------------------------------------------------
# Contracts
# ---------------------------------------------------------------------------
@router.get("/contracts")
def list_contracts(db: Session = Depends(get_db)):
    today = date.today()
    items = [serializers.contract_list_item(c, today) for c in db.query(Contract).order_by(Contract.id.desc()).all()]
    return {"items": items, "count": len(items)}


@router.post("/contracts/upload")
async def upload_contract(
    file: UploadFile = File(...),
    family: str = Form(""),
    version_label: str = Form(""),
    db: Session = Depends(get_db),
):
    filename = file.filename or "upload.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are supported. Please upload a .pdf file.")
    data = await file.read()
    if len(data) == 0:
        raise HTTPException(400, "The file is empty.")
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(400, "The file is larger than 15 MB.")
    try:
        pages = extract_pages(data)
    except PdfError as exc:
        raise HTTPException(400, str(exc))
    if not any((p or "").strip() for p in pages):
        raise HTTPException(
            400,
            "This PDF has no extractable text. It may be a scanned document. OCR is not supported in this version.",
        )
    fhash = sha256_bytes(data)
    existing = db.query(Contract).filter(Contract.file_hash == fhash).first()
    if existing:
        return {
            "duplicate": True,
            "contract_id": existing.id,
            "message": "This file was already uploaded. Opening the existing contract.",
            "page_count": existing.page_count,
        }
    config.ensure_dirs()
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", filename)
    path = config.UPLOAD_DIR / f"{fhash[:12]}_{safe}"
    path.write_bytes(data)
    title = re.sub(r"[_\-.]+", " ", Path(filename).stem).strip().title() or "Uploaded contract"
    c = Contract(
        title=title,
        family=family.strip(),
        version_label=(version_label.strip() or "v1"),
        file_name=filename,
        file_path=str(path),
        file_hash=fhash,
        page_count=len(pages),
        pages=pages,
    )
    db.add(c)
    db.commit()
    pipeline.audit(db, c.id, "contract", c.id, "uploaded", "human", f"{filename} ({len(pages)} page(s))")
    db.commit()
    return {"duplicate": False, "contract_id": c.id, "message": "Uploaded. Analysis started.", "page_count": len(pages)}


@router.get("/contracts/{contract_id}")
def contract_detail(contract_id: int, db: Session = Depends(get_db)):
    c = db.get(Contract, contract_id)
    if c is None:
        raise HTTPException(404, "Contract not found")
    return serializers.serialize_contract_detail(c)


@router.delete("/contracts/{contract_id}")
def delete_contract(contract_id: int, db: Session = Depends(get_db)):
    c = db.get(Contract, contract_id)
    if c is None:
        raise HTTPException(404, "Contract not found")
    if c.file_path:
        try:
            p = Path(c.file_path)
            if p.exists():
                p.unlink()
        except OSError:
            pass
    pipeline.audit(db, None, "contract", c.id, "deleted", "human", f"Deleted contract '{c.title}'")
    db.delete(c)
    db.commit()
    return {"ok": True}


@router.post("/contracts/{contract_id}/analyze")
def analyze_contract(contract_id: int, background: BackgroundTasks, mode: str = "auto", db: Session = Depends(get_db)):
    c = db.get(Contract, contract_id)
    if c is None:
        raise HTTPException(404, "Contract not found")
    c.analysis_status = "processing"
    c.error = ""
    db.commit()

    def _job():
        job_db = SessionLocal()
        try:
            pipeline.run_analysis(job_db, contract_id, mode=mode)
        except Exception:  # noqa: BLE001  (the failure is stored on the run + contract)
            pass
        finally:
            job_db.close()

    background.add_task(_job)
    return {"started": True, "contract_id": contract_id}


@router.get("/contracts/{contract_id}/run")
def contract_run(contract_id: int, db: Session = Depends(get_db)):
    c = db.get(Contract, contract_id)
    if c is None:
        raise HTTPException(404, "Contract not found")
    run = db.query(AnalysisRun).filter(AnalysisRun.contract_id == contract_id).order_by(AnalysisRun.id.desc()).first()
    return {
        "contract_id": contract_id,
        "analysis_status": c.analysis_status,
        "error": c.error,
        "run": serializers.serialize_run(run),
    }


@router.get("/contracts/{contract_id}/highlights")
def contract_highlights(contract_id: int, q: str = "", db: Session = Depends(get_db)):
    """Not used by the UI (page text already contains the quotes). Kept for API completeness."""
    c = db.get(Contract, contract_id)
    if c is None:
        raise HTTPException(404, "Contract not found")
    needle = (q or "").strip().lower()
    hits = []
    for i, page in enumerate(c.pages or [], start=1):
        if needle and needle in (page or "").lower():
            hits.append({"page": i})
    return {"hits": hits}


# ---------------------------------------------------------------------------
# Human decision gate + review queue
# ---------------------------------------------------------------------------
@router.post("/runs/{run_id}/decision")
def decide_run(run_id: int, body: DecisionIn, db: Session = Depends(get_db)):
    run = db.get(AnalysisRun, run_id)
    if run is None:
        raise HTTPException(404, "Run not found")
    if run.status != "paused":
        raise HTTPException(400, "This run is not waiting for a decision.")
    if body.decision not in ("confirm", "reject"):
        raise HTTPException(400, "decision must be 'confirm' or 'reject'.")
    run = pipeline.apply_decision(db, run, body.decision, body.note or "")
    return {"ok": True, "run": serializers.serialize_run(run)}


@router.get("/review")
def review_queue(db: Session = Depends(get_db)):
    today = date.today()
    contracts = {c.id: c for c in db.query(Contract).all()}
    paused_runs = db.query(AnalysisRun).filter(AnalysisRun.status == "paused").order_by(AnalysisRun.id).all()
    decisions = []
    for r in paused_runs:
        c = contracts.get(r.contract_id)
        decisions.append({
            "run": serializers.serialize_run(r),
            "contract_id": r.contract_id,
            "contract_title": c.title if c else "",
            "contract_label": (f"{c.title} — {c.version_label}" if c and c.version_label else (c.title if c else "")),
            "pending_decision": r.pending_decision or {},
        })
    risks = [serializers.serialize_risk(r) for r in db.query(Risk).filter(Risk.review_status == "pending_human").all()]
    obligations = [
        serializers.serialize_obligation(o, contracts.get(o.contract_id), today)
        for o in db.query(Obligation).filter(Obligation.review_status.in_(["needs_review", "pending_human"])).all()
    ]
    fields = [
        dict(serializers.serialize_field(f), contract_id=f.contract_id, contract_title=(contracts[f.contract_id].title if f.contract_id in contracts else ""))
        for f in db.query(ContractField).filter(ContractField.review_status == "needs_review").all()
    ]
    refused = [
        {
            "id": v.id, "contract_id": v.contract_id,
            "contract_title": contracts[v.contract_id].title if v.contract_id in contracts else "",
            "item_type": v.item_type, "item_label": v.item_label, "quote": v.quote, "note": v.note,
        }
        for v in db.query(VerifierLog).filter(VerifierLog.status == "refused").all()
    ]
    return {
        "decisions": decisions,
        "risks": risks,
        "obligations": obligations,
        "fields": fields,
        "refused": refused,
        "counts": {
            "decisions": len(decisions), "risks": len(risks), "obligations": len(obligations),
            "fields": len(fields), "refused": len(refused),
        },
    }


@router.post("/review/risk/{risk_id}")
def decide_risk(risk_id: int, body: ItemDecisionIn, db: Session = Depends(get_db)):
    rk = db.get(Risk, risk_id)
    if rk is None:
        raise HTTPException(404, "Risk flag not found")
    if body.decision not in ("confirm", "reject"):
        raise HTTPException(400, "decision must be confirm or reject")
    rk.review_status = "confirmed" if body.decision == "confirm" else "rejected"
    pipeline.audit(
        db, rk.contract_id, "risk", rk.id,
        "human_confirmed" if body.decision == "confirm" else "human_rejected", "human",
        f"{rk.rule_id}: {rk.title}" + (f" — {body.note}" if body.note else ""),
    )
    c = db.get(Contract, rk.contract_id)
    if c:
        pipeline.recompute_risk(db, c)
    db.commit()
    return serializers.serialize_risk(rk)


@router.post("/review/field/{field_id}")
def decide_field(field_id: int, body: ItemDecisionIn, db: Session = Depends(get_db)):
    f = db.get(ContractField, field_id)
    if f is None:
        raise HTTPException(404, "Field not found")
    if body.decision == "approve":
        f.review_status = "approved"
        f.verified = True
        pipeline.audit(db, f.contract_id, "field", f.id, "human_approved", "human", f"Field '{f.field_name}' approved by human: {f.value[:120]}")
    elif body.decision == "reject":
        f.review_status = "rejected"
        f.value = "Not specified"
        f.source_quote = ""
        pipeline.audit(db, f.contract_id, "field", f.id, "human_rejected", "human", f"Field '{f.field_name}' rejected by human")
    else:
        raise HTTPException(400, "decision must be approve or reject")
    db.commit()
    return serializers.serialize_field(f)


@router.post("/review/obligation/{obligation_id}")
def decide_obligation(obligation_id: int, body: ItemDecisionIn, db: Session = Depends(get_db)):
    ob = db.get(Obligation, obligation_id)
    if ob is None:
        raise HTTPException(404, "Obligation not found")
    if body.decision == "approve":
        ob.review_status = "approved"
        pipeline.audit(db, ob.contract_id, "obligation", ob.id, "human_approved", "human", f"Obligation '{ob.title}' approved by human")
    elif body.decision == "reject":
        ob.review_status = "rejected"
        pipeline.audit(db, ob.contract_id, "obligation", ob.id, "human_rejected", "human", f"Obligation '{ob.title}' rejected by human")
    else:
        raise HTTPException(400, "decision must be approve or reject")
    db.commit()
    c = db.get(Contract, ob.contract_id)
    return serializers.serialize_obligation(ob, c, date.today())


# ---------------------------------------------------------------------------
# Obligations / deadlines
# ---------------------------------------------------------------------------
@router.get("/obligations")
def list_obligations(db: Session = Depends(get_db)):
    today = date.today()
    contracts = {c.id: c for c in db.query(Contract).all()}
    obs = db.query(Obligation).order_by(Obligation.contract_id, Obligation.id).all()
    items = [serializers.serialize_obligation(o, contracts.get(o.contract_id), today) for o in obs if o.review_status != "rejected"]
    return {"items": items}


@router.patch("/obligations/{obligation_id}")
def patch_obligation(obligation_id: int, body: ObligationPatch, db: Session = Depends(get_db)):
    ob = db.get(Obligation, obligation_id)
    if ob is None:
        raise HTTPException(404, "Obligation not found")
    if body.completed is not None:
        ob.completed = bool(body.completed)
        pipeline.audit(
            db, ob.contract_id, "obligation", ob.id,
            "human_completed" if ob.completed else "human_reopened", "human",
            f"Obligation '{ob.title}' marked {'Completed' if ob.completed else 'Open'}",
        )
    if body.responsible_party is not None:
        ob.responsible_party = body.responsible_party.strip()[:200]
        if ob.responsible_party and ob.review_status in ("needs_review", "pending_human"):
            ob.review_status = "approved"
        pipeline.audit(db, ob.contract_id, "obligation", ob.id, "human_edited", "human", f"Responsible party set to '{ob.responsible_party}'")
    if body.due_date is not None:
        ob.due_date = body.due_date.strip() or None
        pipeline.audit(db, ob.contract_id, "obligation", ob.id, "human_edited", "human", f"Due date set to '{ob.due_date or 'none'}'")
    if body.title is not None and body.title.strip():
        ob.title = body.title.strip()[:250]
        pipeline.audit(db, ob.contract_id, "obligation", ob.id, "human_edited", "human", "Obligation title edited")
    db.commit()
    c = db.get(Contract, ob.contract_id)
    return serializers.serialize_obligation(ob, c, date.today())


@router.get("/deadlines")
def list_deadlines(db: Session = Depends(get_db)):
    today = date.today()
    contracts = db.query(Contract).filter(Contract.analysis_status.in_(["done", "paused"])).all()
    return {"items": serializers.build_deadlines(contracts, today)}


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    today = date.today()
    contracts = db.query(Contract).order_by(Contract.id).all()
    analyzed = [c for c in contracts if c.analysis_status in ("done", "paused")]
    deadlines = serializers.build_deadlines(analyzed, today)
    open_deadlines = [d for d in deadlines if d["status"] != "Completed"]
    overdue = [d for d in open_deadlines if d["status"] == "Overdue"]
    due_soon = [d for d in open_deadlines if d["status"] == "Due soon"]

    all_obs = []
    for c in analyzed:
        for o in c.obligations:
            if o.review_status != "rejected":
                all_obs.append((c, o))
    open_obs = [o for _, o in all_obs if not o.completed]
    completed_obs = [o for _, o in all_obs if o.completed]

    active_contracts = 0
    expiring_soon = 0
    for c in analyzed:
        exp = (c.metrics or {}).get("expiration_date")
        if not exp:
            active_contracts += 1
            continue
        st, days = date_status(exp, today)
        if st != "Overdue":
            active_contracts += 1
        if st == "Due soon" or (days is not None and 0 <= days <= 60):
            expiring_soon += 1

    paused_runs = []
    for c in analyzed:
        for r in c.runs:
            if r.status == "paused":
                paused_runs.append({
                    "run_id": r.id, "contract_id": c.id, "contract_title": c.title,
                    "contract_label": (f"{c.title} — {c.version_label}" if c.version_label else c.title),
                })

    review_items = sum(serializers.review_count(c) for c in analyzed)
    refused_total = db.query(VerifierLog).filter(VerifierLog.status == "refused").count()
    verified_total = db.query(VerifierLog).filter(VerifierLog.status == "verified").count()
    needs_review_total = db.query(VerifierLog).filter(VerifierLog.status == "needs_review").count()

    breakdown = {"High": 0, "Medium": 0, "Low": 0}
    for c in analyzed:
        for r in c.risks:
            if r.review_status == "rejected":
                continue
            key = r.severity.capitalize()
            breakdown[key] = breakdown.get(key, 0) + 1

    months = {}
    for d in open_deadlines:
        m = (d["date"] or "")[:7]
        if not m:
            continue
        entry = months.setdefault(m, {"month": m, "count": 0, "overdue": 0})
        entry["count"] += 1
        if d["status"] == "Overdue":
            entry["overdue"] += 1
    timeline_months = sorted(months.values(), key=lambda x: x["month"])

    insights = []
    overdue_renewals = [d for d in overdue if d["kind"] == "Renewal notice"]
    if overdue_renewals:
        titles = ", ".join(sorted(set(d["contract_title"] for d in overdue_renewals)))
        insights.append({
            "tone": "danger",
            "title": f"{len(overdue_renewals)} renewal notice deadline(s) already passed",
            "detail": f"{titles}. Auto-renewal has likely taken effect. Confirm the status with the other party.",
        })
    upcoming_renewals = [
        d for d in open_deadlines
        if d["kind"] in ("Renewal notice", "Expiration") and d["status"] in ("Due soon", "Upcoming")
        and d["days_until"] is not None and d["days_until"] <= 60
    ]
    insights.append({
        "tone": "warning" if upcoming_renewals else "info",
        "title": f"{len(upcoming_renewals)} renewal or expiry date(s) in the next 60 days",
        "detail": "; ".join(f"{d['title']} on {format_date(d['date'])}" for d in upcoming_renewals[:4]) or "No renewal or expiry falls in the next 60 days.",
    })
    by_cur = {}
    for c in analyzed:
        m = c.metrics or {}
        if m.get("annual_value") and m.get("currency"):
            cur = m["currency"]
            by_cur.setdefault(cur, {"total": 0.0, "n": 0})
            by_cur[cur]["total"] += float(m["annual_value"])
            by_cur[cur]["n"] += 1
    if by_cur:
        detail = "; ".join(f"{cur} {v['total']:,.0f}/year across {v['n']} contract(s)" for cur, v in by_cur.items())
        insights.append({"tone": "info", "title": "Total annual contract value (from verified fields)", "detail": detail})
    laws = {}
    for c in analyzed:
        law = (c.metrics or {}).get("governing_law") or "Not specified"
        laws[law] = laws.get(law, 0) + 1
    if laws:
        insights.append({
            "tone": "info",
            "title": "Governing laws across the portfolio",
            "detail": ", ".join(f"{k} ({v})" for k, v in sorted(laws.items())),
        })

    kpis = {
        "total_contracts": len(contracts),
        "analyzed_contracts": len(analyzed),
        "active_contracts": active_contracts,
        "expiring_soon": expiring_soon,
        "overdue_deadlines": len(overdue),
        "due_soon_deadlines": len(due_soon),
        "open_obligations": len(open_obs),
        "completed_obligations": len(completed_obs),
        "review_items": review_items,
        "paused_runs": len(paused_runs),
        "claims_verified": verified_total,
        "claims_needs_review": needs_review_total,
        "claims_refused": refused_total,
    }
    recent_activity = [serializers.serialize_audit(e) for e in db.query(AuditEvent).order_by(AuditEvent.id.desc()).limit(8).all()]
    recent_contracts = [serializers.contract_list_item(c, today) for c in sorted(contracts, key=lambda x: x.id, reverse=True)[:5]]
    return {
        "today": today.isoformat(),
        "kpis": kpis,
        "risk_breakdown": breakdown,
        "timeline_months": timeline_months,
        "insights": insights,
        "paused_runs": paused_runs,
        "upcoming_deadlines": open_deadlines[:8],
        "all_deadlines_count": len(deadlines),
        "recent_contracts": recent_contracts,
        "recent_activity": recent_activity,
    }


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------
@router.post("/compare")
def compare_contracts(body: CompareIn, db: Session = Depends(get_db)):
    if body.contract_a_id == body.contract_b_id:
        raise HTTPException(400, "Choose two different contracts to compare.")
    a = db.get(Contract, body.contract_a_id)
    b = db.get(Contract, body.contract_b_id)
    if a is None or b is None:
        raise HTTPException(404, "Contract not found")
    if a.analysis_status not in ("done", "paused") or b.analysis_status not in ("done", "paused"):
        raise HTTPException(400, "Both contracts must be analyzed before comparing.")
    return comparison_service.compare_contracts(db, a, b)


@router.get("/comparisons")
def list_comparisons(db: Session = Depends(get_db)):
    rows = db.query(Comparison).order_by(Comparison.id.desc()).limit(20).all()
    out = []
    for r in rows:
        a = db.get(Contract, r.contract_a_id)
        b = db.get(Contract, r.contract_b_id)
        out.append(comparison_service.serialize_comparison(r, a, b))
    return {"items": out}


# ---------------------------------------------------------------------------
# Assistant
# ---------------------------------------------------------------------------
@router.post("/assistant/ask")
def ask(body: AskIn, db: Session = Depends(get_db)):
    if not body.question or not body.question.strip():
        raise HTTPException(400, "Please type a question.")
    return assistant_service.answer_question(db, body.question.strip(), body.contract_id)


@router.get("/assistant/history")
def chat_history(contract_id: Optional[int] = None, db: Session = Depends(get_db)):
    q = db.query(ChatMessage)
    if contract_id is not None:
        q = q.filter(ChatMessage.contract_id == contract_id)
    msgs = q.order_by(ChatMessage.id.desc()).limit(50).all()
    msgs.reverse()
    return {
        "items": [
            {
                "id": m.id, "contract_id": m.contract_id, "question": m.question, "answer": m.answer,
                "citations": m.citations or [], "grounded": bool(m.grounded), "not_found": bool(m.not_found),
                "provider": m.provider, "created_at": m.created_at.isoformat() + "Z",
            }
            for m in msgs
        ]
    }


# ---------------------------------------------------------------------------
# Audit trail
# ---------------------------------------------------------------------------
@router.get("/audit")
def audit_trail(contract_id: Optional[int] = None, limit: int = 200, db: Session = Depends(get_db)):
    q = db.query(AuditEvent)
    if contract_id is not None:
        q = q.filter(AuditEvent.contract_id == contract_id)
    rows = q.order_by(AuditEvent.id.desc()).limit(min(limit, 500)).all()
    contracts = {c.id: c.title for c in db.query(Contract).all()}
    items = []
    for e in rows:
        d = serializers.serialize_audit(e)
        d["contract_title"] = contracts.get(e.contract_id, "")
        items.append(d)
    return {"items": items}


# ---------------------------------------------------------------------------
# Evaluation (D5)
# ---------------------------------------------------------------------------
def _read_eval():
    path = config.EVAL_RESULTS
    if not path.exists():
        return {"available": False}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        data["available"] = True
        return data
    except Exception:  # noqa: BLE001
        return {"available": False}


@router.get("/eval/latest")
def eval_latest():
    return _read_eval()


@router.post("/eval/run")
def eval_run():
    script = config.EVAL_DIR / "evaluate.py"
    if not script.exists():
        raise HTTPException(404, "evaluation/evaluate.py not found")
    try:
        proc = subprocess.run(
            [sys.executable, str(script)], capture_output=True, text=True, timeout=300, cwd=str(config.BACKEND_DIR)
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(500, "Evaluation timed out.")
    if proc.returncode != 0:
        raise HTTPException(500, "Evaluation failed: " + (proc.stderr or proc.stdout or "")[-600:])
    return _read_eval()
