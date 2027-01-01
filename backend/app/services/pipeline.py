"""Agentic analysis pipeline: parse -> extract -> verify -> rules -> human gate -> store.

Every step is written to the analysis run (observable) and to the audit trail.
The verifier and the rules engine never call a model.
"""
from datetime import date, datetime

from ..constants import FIELD_LABELS, FIELD_ORDER, NOT_SPECIFIED
from ..models import (
    AnalysisCache,
    AnalysisRun,
    AuditEvent,
    Contract,
    ContractField,
    Obligation,
    Party,
    Risk,
    VerifierLog,
)
from . import ai_service, extractor_deterministic, rules_engine, verifier
from .chunking import iter_sentences
from .dates import format_date


def audit(db, contract_id, entity_type, entity_id, action, actor="agent", detail=""):
    db.add(AuditEvent(contract_id=contract_id, entity_type=entity_type, entity_id=entity_id, action=action, actor=actor, detail=detail))


def _step(run, db, key, label, status="done", detail=""):
    steps = list(run.steps or [])
    steps.append({"key": key, "label": label, "status": status, "detail": detail, "at": datetime.utcnow().isoformat() + "Z"})
    run.steps = steps
    run.current_step = key
    db.commit()


def choose_providers(mode="auto"):
    if mode == "deterministic":
        return []
    return ai_service.active_providers()


def clear_analysis(db, contract):
    for model in (Party, ContractField, Obligation, Risk, VerifierLog, AnalysisRun):
        db.query(model).filter(model.contract_id == contract.id).delete(synchronize_session=False)
    db.commit()


def _verify(db, contract, item_type, label, quote, page, pages, stats):
    res = verifier.verify_claim(quote, page, pages)
    if res["status"] != "missing":
        db.add(
            VerifierLog(
                contract_id=contract.id,
                item_type=item_type,
                item_label=(label or "")[:200],
                quote=quote or "",
                claimed_page=page if isinstance(page, int) else None,
                found_page=res["page"],
                status=res["status"],
                similarity=res["similarity"],
                note=res["note"],
            )
        )
        stats[res["status"]] = stats.get(res["status"], 0) + 1
    return res


def build_summary(category, parties, verified_fields, metrics, n_obligations, n_risks):
    party_bits = [f"{p['role']} ({p['name']})" for p in parties]
    bits = [f"{category} between {' and '.join(party_bits)}." if party_bits else f"{category}."]
    if metrics.get("effective_date"):
        bits.append(f"Effective from {format_date(metrics['effective_date'])}.")
    if metrics.get("expiration_date"):
        bits.append(f"Expires on {format_date(metrics['expiration_date'])}.")
    else:
        bits.append("No fixed expiration date was found.")
    if metrics.get("auto_renewal"):
        s = "The contract renews automatically"
        if metrics.get("renewal_term_months"):
            s += f" for {metrics['renewal_term_months']}-month terms"
        if metrics.get("renewal_notice_deadline"):
            s += f"; non-renewal notice is due by {format_date(metrics['renewal_notice_deadline'])}"
        bits.append(s + ".")
    if metrics.get("payment_term_days"):
        bits.append(f"Payment terms: Net {metrics['payment_term_days']} days.")
    if metrics.get("notice_period_days"):
        bits.append(f"Termination for convenience needs {metrics['notice_period_days']} days notice.")
    if metrics.get("early_termination_fee"):
        bits.append(f"Early termination fee: {metrics['early_termination_fee']}.")
    if metrics.get("price_escalation"):
        bits.append(f"Automatic price escalation: {metrics['price_escalation']}.")
    if metrics.get("governing_law"):
        bits.append(f"Governing law: {metrics['governing_law']}.")
    bits.append(f"Obligations found: {n_obligations}. Items flagged for review: {n_risks}.")
    return " ".join(bits)


def run_analysis(db, contract_id, mode="auto", today=None):
    today = today or date.today()
    contract = db.get(Contract, contract_id)
    if contract is None:
        raise ValueError("Contract not found")
    clear_analysis(db, contract)

    pages = list(contract.pages or [])
    run = AnalysisRun(contract_id=contract.id, status="running", steps=[], pending_decision={})
    db.add(run)
    contract.analysis_status = "processing"
    contract.error = ""
    db.commit()

    stats = {}
    try:
        words = sum(len((p or "").split()) for p in pages)
        _step(run, db, "parse", "Parse document", "done", f"{len(pages)} page(s), {words} words. Page numbers kept.")
        if not pages or not any((p or "").strip() for p in pages):
            raise ValueError("No text could be extracted from this PDF. Scanned PDFs need OCR, which is out of scope for this version.")

        # ---------------- Step: extraction ----------------
        payload = None
        provider_used = ""
        providers = choose_providers(mode)
        cache = db.get(AnalysisCache, contract.file_hash) if contract.file_hash else None
        if cache is not None and mode != "refresh" and providers:
            payload = cache.payload
            provider_used = f"cache:{cache.provider}"
            _step(run, db, "extract", "Extraction (cached)", "done", f"Replayed cached analysis for this file hash ({cache.provider})")
        elif providers:
            try:
                payload, provider_used = ai_service.extract_contract(pages, providers)
                db.merge(AnalysisCache(file_hash=contract.file_hash, provider=provider_used, payload=payload))
                db.commit()
                _step(run, db, "extract", f"Extraction (LLM: {provider_used})", "done", "Model proposed fields, parties and obligations with quotes")
            except Exception as exc:  # noqa: BLE001
                payload = None
                _step(run, db, "extract", "Extraction (LLM failed, deterministic fallback)", "fallback", str(exc)[:180])
        if payload is None:
            payload = extractor_deterministic.extract(pages)
            provider_used = "deterministic"
            if not providers:
                _step(run, db, "extract", "Extraction (deterministic fallback)", "done", "No LLM key configured. Used the built-in deterministic extractor.")
            elif not (run.steps and run.steps[-1]["status"] == "fallback"):
                _step(run, db, "extract", "Extraction (deterministic fallback)", "done", "Used the built-in deterministic extractor.")
        run.provider = provider_used
        contract.provider = provider_used

        # ---------------- Step: D1 verification + storage ----------------
        stored_parties = []
        for p in payload.get("parties") or []:
            name = (p.get("name") or "").strip()
            role = (p.get("role") or "").strip()
            if not name:
                continue
            res = _verify(db, contract, "party", f"{role}: {name}", p.get("quote"), p.get("page"), pages, stats)
            if res["status"] == "refused":
                continue
            party = Party(
                contract_id=contract.id, name=name[:300], role=role[:120],
                source_quote=p.get("quote") or "", page=res["page"],
                verified=res["status"] == "verified",
            )
            db.add(party)
            stored_parties.append(party)

        stored_fields = {}
        fields_payload = payload.get("fields") or {}
        for name in FIELD_ORDER:
            f = fields_payload.get(name) or {}
            value = (f.get("value") or "").strip() if isinstance(f, dict) else str(f or "").strip()
            quote = (f.get("quote") or "") if isinstance(f, dict) else ""
            page = f.get("page") if isinstance(f, dict) else None
            section = (f.get("section") or "") if isinstance(f, dict) else ""
            if not value or value.lower() == NOT_SPECIFIED.lower():
                cf = ContractField(contract_id=contract.id, field_name=name, value=NOT_SPECIFIED, source_quote="", page=None, section="", verified=False, review_status="not_specified")
            else:
                res = _verify(db, contract, "field", FIELD_LABELS.get(name, name), quote, page, pages, stats)
                if res["status"] == "refused":
                    cf = ContractField(contract_id=contract.id, field_name=name, value=NOT_SPECIFIED, source_quote="", page=None, section=section, verified=False, review_status="refused", note=res["note"])
                elif res["status"] == "verified":
                    cf = ContractField(contract_id=contract.id, field_name=name, value=value[:2000], source_quote=quote, page=res["page"], section=section, verified=True, review_status="auto", note=res["note"])
                elif res["status"] == "missing":
                    cf = ContractField(contract_id=contract.id, field_name=name, value=value[:2000], source_quote="", page=None, section=section, verified=False, review_status="needs_review", note="No supporting quote was provided. Needs human review.")
                else:
                    cf = ContractField(contract_id=contract.id, field_name=name, value=value[:2000], source_quote=quote, page=res["page"], section=section, verified=False, review_status="needs_review", note=res["note"])
            db.add(cf)
            stored_fields[name] = cf

        stored_obligations = []
        for o in payload.get("obligations") or []:
            title = (o.get("title") or "").strip()[:250] or "Obligation"
            quote = o.get("quote") or ""
            res = _verify(db, contract, "obligation", title, quote, o.get("page"), pages, stats)
            if res["status"] == "refused":
                continue
            if res["status"] == "missing":
                review_status = "needs_review"
                note = "No supporting quote was provided. Needs human review."
            elif res["status"] == "verified":
                review_status = "auto"
                note = ""
            else:
                review_status = "needs_review"
                note = res["note"]
            ob = Obligation(
                contract_id=contract.id, title=title,
                description=(o.get("description") or quote or "")[:2000],
                responsible_party=(o.get("responsible_party") or "").strip()[:200],
                beneficiary=(o.get("beneficiary") or "").strip()[:200],
                due_date=(o.get("due_date") or None),
                due_rule=(o.get("due_rule") or "").strip()[:300],
                frequency=(o.get("frequency") or "").strip()[:40],
                source_quote=quote, page=res["page"] if res["page"] else o.get("page"),
                section=(o.get("section") or "")[:200],
                verified=res["status"] == "verified", review_status=review_status, note=note,
            )
            db.add(ob)
            stored_obligations.append(ob)
        db.flush()
        _step(
            run, db, "verify", "Evidence verification", "done",
            f"{stats.get('verified', 0)} verified, {stats.get('needs_review', 0)} downgraded to needs review, {stats.get('refused', 0)} refused (quote not found)",
        )

        # ---------------- Step: D2 rules engine ----------------
        sentences = iter_sentences(pages)
        verified_fields_payload = {}
        for name, cf in stored_fields.items():
            if cf.verified and cf.review_status == "auto" and cf.value != NOT_SPECIFIED:
                verified_fields_payload[name] = {"value": cf.value, "quote": cf.source_quote, "page": cf.page, "section": cf.section, "found": True}
            else:
                verified_fields_payload[name] = {"value": NOT_SPECIFIED, "quote": "", "page": None, "section": "", "found": False}
        ob_dicts = [{"title": ob.title, "responsible_party": ob.responsible_party, "due_rule": ob.due_rule, "due_date": ob.due_date} for ob in stored_obligations]
        result = rules_engine.evaluate(
            {"pages": pages, "sentences": sentences, "fields": verified_fields_payload, "obligations": ob_dicts}, today=today
        )
        metrics = result["metrics"]

        for ob, ob_d in zip(stored_obligations, ob_dicts):
            if ob_d.get("needs_review"):
                if ob.review_status == "auto":
                    ob.review_status = "needs_review"
                extra = "Needs review: " + ob_d.get("completeness_note", "") + "."
                ob.note = (ob.note + " " + extra).strip() if ob.note else extra

        stored_risks = []
        for r in result["risks"]:
            rk = Risk(
                contract_id=contract.id, rule_id=r["rule_id"], severity=r["severity"], title=r["title"],
                explanation=r["explanation"], source_quote=r.get("source_quote") or "",
                page=r.get("page"), suggested_question=r.get("suggested_question") or "",
                review_status="auto",
            )
            db.add(rk)
            stored_risks.append(rk)
        db.flush()
        _step(
            run, db, "rules", "Risk rules & date calculations", "done",
            f"{len(stored_risks)} risk flag(s). Risk score {metrics.get('risk_score', 0)} ({metrics.get('risk_level')}) computed in code.",
        )

        # ---------------- Step: D3 human decision gate ----------------
        pending = []
        for rk in stored_risks:
            if rk.severity == "high":
                rk.review_status = "pending_human"
                pending.append({
                    "type": "risk", "id": rk.id, "rule_id": rk.rule_id, "severity": rk.severity,
                    "title": rk.title, "explanation": rk.explanation, "quote": rk.source_quote,
                    "page": rk.page, "question": rk.suggested_question,
                })
        for ob in stored_obligations:
            if not (ob.responsible_party or "").strip():
                ob.review_status = "pending_human"
                pending.append({
                    "type": "obligation", "id": ob.id, "title": ob.title,
                    "explanation": "This obligation has no clear responsible party.",
                    "quote": ob.source_quote, "page": ob.page,
                    "question": "Who is responsible for this obligation?",
                })

        # ---------------- Summary + contract metadata ----------------
        party_dicts = [{"name": p.name, "role": p.role} for p in stored_parties]
        score = rules_engine.compute_risk_score(stored_risks)
        metrics["risk_score"] = score
        metrics["risk_level"] = rules_engine.risk_level(score)
        contract.title = ((payload.get("title") or "").strip() or contract.title or "Untitled contract")[:250]
        contract.category = ((payload.get("category") or "").strip() or contract.category or "Business contract")[:120]
        if not contract.family:
            contract.family = contract.title
        contract.metrics = metrics
        contract.risk_score = score
        contract.summary = build_summary(contract.category, party_dicts, verified_fields_payload, metrics, len(stored_obligations), len(stored_risks))
        contract.provider = provider_used
        run.provider = provider_used
        run.summary_counts = {
            "verified": stats.get("verified", 0),
            "needs_review": stats.get("needs_review", 0),
            "refused": stats.get("refused", 0),
            "fields_verified": len([f for f in stored_fields.values() if f.verified]),
            "parties": len(stored_parties),
            "obligations": len(stored_obligations),
            "risks": len(stored_risks),
        }

        if pending:
            run.status = "paused"
            run.pending_decision = {
                "reason": "High-severity risk flag(s) need a human decision before they are treated as facts.",
                "items": pending,
                "created_at": datetime.utcnow().isoformat() + "Z",
            }
            contract.analysis_status = "paused"
            _step(run, db, "gate", "Human decision gate", "paused", f"{len(pending)} item(s) need your decision. The run is paused.")
            audit(db, contract.id, "analysis_run", run.id, "analysis_paused", "agent", f"Run paused: {len(pending)} item(s) await human review")
        else:
            run.pending_decision = {}
            run.status = "done"
            run.finished_at = datetime.utcnow()
            contract.analysis_status = "done"
            contract.analyzed_at = datetime.utcnow()
            _step(run, db, "gate", "Human decision gate", "done", "No high-severity item needed a decision. Gate cleared.")
            _step(run, db, "store", "Results stored", "done", "Verified results and audit events saved.")
            audit(db, contract.id, "analysis_run", run.id, "analysis_completed", "agent", f"Analysis complete: {stats.get('verified', 0)} claims verified, {stats.get('needs_review', 0)} downgraded, {stats.get('refused', 0)} refused.")
        db.commit()
        return run
    except Exception as exc:  # noqa: BLE001
        run.status = "failed"
        run.current_step = "failed"
        contract.analysis_status = "failed"
        contract.error = str(exc)[:500]
        steps = list(run.steps or [])
        steps.append({"key": "failed", "label": "Analysis failed", "status": "failed", "detail": str(exc)[:300], "at": datetime.utcnow().isoformat() + "Z"})
        run.steps = steps
        audit(db, contract.id, "analysis_run", run.id, "analysis_failed", "agent", str(exc)[:300])
        db.commit()
        raise


def apply_decision(db, run, decision, note="", actor="human"):
    """D3: apply a human decision to a paused run, then resume it."""
    contract = db.get(Contract, run.contract_id)
    pending = run.pending_decision or {}
    items = pending.get("items") or []
    if decision not in ("confirm", "reject"):
        raise ValueError("decision must be 'confirm' or 'reject'")
    for it in items:
        if it.get("type") == "risk":
            rk = db.get(Risk, it["id"])
            if rk:
                rk.review_status = "confirmed" if decision == "confirm" else "rejected"
        elif it.get("type") == "obligation":
            ob = db.get(Obligation, it["id"])
            if ob:
                ob.review_status = "approved" if decision == "confirm" else "rejected"

    steps = list(run.steps or [])
    if decision == "confirm":
        label = "Human decision: confirmed"
        detail = f"Human confirmed {len(items)} item(s)." + (f" Note: {note}" if note else "")
    else:
        label = "Human decision: rejected"
        detail = f"Human rejected {len(items)} item(s). They are excluded from the active register." + (f" Note: {note}" if note else "")
    steps.append({"key": "human", "label": label, "status": "done", "detail": detail, "at": datetime.utcnow().isoformat() + "Z"})
    steps.append({"key": "done", "label": "Analysis complete", "status": "done", "detail": "Run resumed and finished after the human decision.", "at": datetime.utcnow().isoformat() + "Z"})
    run.steps = steps
    run.status = "done"
    run.pending_decision = {}
    run.finished_at = datetime.utcnow()
    contract.analysis_status = "done"
    contract.analyzed_at = datetime.utcnow()
    db.flush()
    contract.risk_score = rules_engine.compute_risk_score(contract.risks)
    metrics = dict(contract.metrics or {})
    metrics["risk_score"] = contract.risk_score
    metrics["risk_level"] = rules_engine.risk_level(contract.risk_score)
    contract.metrics = metrics
    audit(db, contract.id, "analysis_run", run.id, "human_confirmed" if decision == "confirm" else "human_rejected", actor, detail)
    db.commit()
    return run


def recompute_risk(db, contract):
    db.flush()
    score = rules_engine.compute_risk_score(contract.risks)
    contract.risk_score = score
    metrics = dict(contract.metrics or {})
    metrics["risk_score"] = score
    metrics["risk_level"] = rules_engine.risk_level(score)
    contract.metrics = metrics
    db.commit()
    return score
