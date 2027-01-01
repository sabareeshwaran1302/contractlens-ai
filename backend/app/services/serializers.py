"""API serializers + deterministic deadline timeline builder."""
from datetime import date

from ..constants import FIELD_LABELS, FIELD_ORDER
from . import rules_engine
from .dates import date_status


def _iso(dt):
    return dt.isoformat() + "Z" if dt else None


def serialize_risk(rk):
    return {
        "id": rk.id, "contract_id": rk.contract_id, "rule_id": rk.rule_id, "severity": rk.severity,
        "title": rk.title, "explanation": rk.explanation, "source_quote": rk.source_quote,
        "page": rk.page, "suggested_question": rk.suggested_question, "review_status": rk.review_status,
    }


def serialize_field(f):
    return {
        "id": f.id, "field_name": f.field_name, "label": FIELD_LABELS.get(f.field_name, f.field_name),
        "value": f.value, "source_quote": f.source_quote, "page": f.page, "section": f.section,
        "verified": bool(f.verified), "review_status": f.review_status, "note": f.note,
    }


def serialize_party(p):
    return {
        "id": p.id, "name": p.name, "role": p.role, "source_quote": p.source_quote,
        "page": p.page, "verified": bool(p.verified),
    }


def obligation_status(ob, today):
    if ob.review_status == "rejected":
        return "Rejected"
    if ob.completed:
        return "Completed"
    if ob.review_status in ("needs_review", "pending_human"):
        return "Needs review"
    if ob.due_date:
        st, _ = date_status(ob.due_date, today)
        return st or "Ongoing"
    return "Ongoing"


def serialize_obligation(ob, contract, today=None):
    today = today or date.today()
    st, days = date_status(ob.due_date, today) if ob.due_date else (None, None)
    return {
        "id": ob.id, "contract_id": ob.contract_id, "contract_title": contract.title if contract else "",
        "title": ob.title, "description": ob.description, "responsible_party": ob.responsible_party,
        "beneficiary": ob.beneficiary, "due_date": ob.due_date, "due_rule": ob.due_rule,
        "frequency": ob.frequency, "status": obligation_status(ob, today),
        "days_until": days if not ob.completed else None, "source_quote": ob.source_quote,
        "page": ob.page, "section": ob.section, "verified": bool(ob.verified),
        "review_status": ob.review_status, "completed": bool(ob.completed), "note": ob.note,
    }


def build_deadlines(contracts, today=None):
    today = today or date.today()
    out = []
    for c in contracts:
        m = c.metrics or {}
        if m.get("expiration_date"):
            st, days = date_status(m["expiration_date"], today)
            out.append({
                "key": f"c{c.id}-exp", "contract_id": c.id, "contract_title": c.title,
                "title": f"{c.title} expires", "kind": "Expiration", "date": m["expiration_date"],
                "status": st, "days_until": days, "source": "Expiration date (verified field)",
                "page": None, "obligation_id": None,
            })
        if m.get("auto_renewal") and m.get("renewal_notice_deadline"):
            st, days = date_status(m["renewal_notice_deadline"], today)
            out.append({
                "key": f"c{c.id}-ren", "contract_id": c.id, "contract_title": c.title,
                "title": f"{c.title}: non-renewal notice due", "kind": "Renewal notice",
                "date": m["renewal_notice_deadline"], "status": st, "days_until": days,
                "source": "Computed in code: expiry minus renewal notice period",
                "page": None, "obligation_id": None,
            })
        for ob in c.obligations:
            if ob.review_status == "rejected" or not ob.due_date:
                continue
            if ob.completed:
                st, days = "Completed", None
            else:
                st, days = date_status(ob.due_date, today)
            out.append({
                "key": f"o{ob.id}", "contract_id": c.id, "contract_title": c.title, "title": ob.title,
                "kind": "Obligation", "date": ob.due_date, "status": st, "days_until": days,
                "source": ob.due_rule or "Explicit due date", "page": ob.page, "obligation_id": ob.id,
            })
    out.sort(key=lambda x: (x["date"] or "", x["title"]))
    return out


def review_count(c):
    n = 0
    n += len([r for r in c.risks if r.review_status == "pending_human"])
    n += len([o for o in c.obligations if o.review_status in ("needs_review", "pending_human")])
    n += len([f for f in c.fields if f.review_status == "needs_review"])
    return n


def contract_list_item(c, today=None):
    today = today or date.today()
    m = c.metrics or {}
    deadlines = build_deadlines([c], today)
    active = [d for d in deadlines if d["status"] != "Completed"]
    overdue = [d for d in active if d["status"] == "Overdue"]
    next_dl = overdue[0] if overdue else (active[0] if active else None)
    obligations = [o for o in c.obligations if o.review_status != "rejected"]
    return {
        "id": c.id, "title": c.title, "family": c.family, "version_label": c.version_label,
        "category": c.category, "file_name": c.file_name, "page_count": c.page_count,
        "uploaded_at": _iso(c.uploaded_at), "analyzed_at": _iso(c.analyzed_at),
        "analysis_status": c.analysis_status, "risk_score": c.risk_score,
        "risk_level": rules_engine.risk_level(c.risk_score), "provider": c.provider,
        "is_demo": bool(c.is_demo), "summary": c.summary,
        "obligations_count": len(obligations),
        "completed_obligations": len([o for o in obligations if o.completed]),
        "open_obligations": len([o for o in obligations if not o.completed]),
        "review_count": review_count(c),
        "overdue_count": len(overdue),
        "next_deadline": next_dl,
        "expiration_date": m.get("expiration_date"),
        "effective_date": m.get("effective_date"),
        "governing_law": m.get("governing_law"),
        "contract_value": m.get("contract_value"),
    }


def serialize_run(run):
    if run is None:
        return None
    return {
        "id": run.id, "contract_id": run.contract_id, "status": run.status,
        "current_step": run.current_step, "steps": run.steps or [],
        "pending_decision": run.pending_decision or {}, "provider": run.provider,
        "summary_counts": run.summary_counts or {},
        "created_at": _iso(run.created_at), "finished_at": _iso(run.finished_at),
    }


def serialize_contract_detail(c, today=None):
    today = today or date.today()
    fields_sorted = sorted(c.fields, key=lambda f: FIELD_ORDER.index(f.field_name) if f.field_name in FIELD_ORDER else 99)
    risks = [r for r in c.risks if r.review_status != "rejected"]
    obligations = [o for o in c.obligations if o.review_status != "rejected"]
    run = max(c.runs, key=lambda r: r.id) if c.runs else None
    return {
        "id": c.id, "title": c.title, "family": c.family, "version_label": c.version_label,
        "category": c.category, "file_name": c.file_name, "page_count": c.page_count,
        "uploaded_at": _iso(c.uploaded_at), "analyzed_at": _iso(c.analyzed_at),
        "analysis_status": c.analysis_status, "summary": c.summary, "risk_score": c.risk_score,
        "risk_level": rules_engine.risk_level(c.risk_score), "provider": c.provider,
        "is_demo": bool(c.is_demo), "error": c.error, "pages": c.pages or [],
        "metrics": c.metrics or {},
        "parties": [serialize_party(p) for p in c.parties],
        "fields": [serialize_field(f) for f in fields_sorted],
        "obligations": [serialize_obligation(o, c, today) for o in obligations],
        "risks": [serialize_risk(r) for r in risks],
        "deadlines": build_deadlines([c], today),
        "run": serialize_run(run),
        "verifier_logs": [
            {
                "id": v.id, "item_type": v.item_type, "item_label": v.item_label, "quote": v.quote,
                "claimed_page": v.claimed_page, "found_page": v.found_page, "status": v.status,
                "similarity": v.similarity, "note": v.note,
            }
            for v in c.verifier_logs
        ],
    }


def serialize_audit(ev):
    return {
        "id": ev.id, "contract_id": ev.contract_id, "entity_type": ev.entity_type,
        "entity_id": ev.entity_id, "action": ev.action, "actor": ev.actor,
        "detail": ev.detail, "created_at": _iso(ev.created_at),
    }
