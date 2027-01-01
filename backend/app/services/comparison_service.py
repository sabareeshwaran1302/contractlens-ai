"""Clause-aware version comparison + deterministic field diff + impact explanation.

Text changes are detected by code (difflib). An AI impact note is added only when
an LLM provider is configured; otherwise a rule-based template explains the
impact. The response marks which part is a text change and which is interpretation.
"""
import difflib
import re

from ..models import AuditEvent, Comparison
from . import ai_service
from .chunking import split_sections
from .dates import format_date
from .pipeline import audit
from .verifier import normalize


def _heading_key(section):
    return re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", section or "").strip().lower()


def _word_diff(before, after):
    a, b = before.split(), after.split()
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    bits = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        old = " ".join(a[i1:i2])
        new = " ".join(b[j1:j2])
        if tag == "replace":
            bits.append(f"'{old}' -> '{new}'")
        elif tag == "delete":
            bits.append(f"removed '{old}'")
        elif tag == "insert":
            bits.append(f"added '{new}'")
    return bits


FIELD_CHANGE_DEFS = [
    ("payment_term_days", "Payment term", lambda v: f"Net {v} days" if v else "Not stated"),
    ("governing_law", "Governing law", lambda v: v or "Not specified"),
    ("early_termination_fee", "Early-termination fee", lambda v: v or "None"),
    ("notice_period_days", "Termination notice period", lambda v: f"{v} days" if v else "Not stated"),
    ("expiration_date", "Expiration date", lambda v: format_date(v) if v else "Not specified"),
    ("effective_date", "Effective date", lambda v: format_date(v) if v else "Not specified"),
    ("renewal_notice_days", "Renewal notice period", lambda v: f"{v} days" if v else "Not stated"),
    ("auto_renewal", "Auto-renewal", lambda v: "Yes" if v else "No"),
    ("price_escalation", "Price escalation", lambda v: v or "None"),
    ("contract_value", "Contract value", lambda v: v or "Not specified"),
]

IMPACTS = {
    "payment_term_days": "The payment deadline changed. A shorter term means invoices must be paid earlier; check that cash flow supports the new deadline.",
    "governing_law": "A change of governing law changes which courts and legal rules apply to disputes. Legal review is recommended.",
    "early_termination_fee": "The cost of ending the contract early changed. A new fee increases the exit cost.",
    "notice_period_days": "The notice period to end the contract changed. This changes how far ahead the exit must be planned.",
    "expiration_date": "The end date of the contract changed. Update the renewal and review calendar.",
    "effective_date": "The start date of the contract changed.",
    "renewal_notice_days": "The notice window for non-renewal changed. Update the renewal deadline.",
    "auto_renewal": "Automatic renewal was added or removed. This changes what happens at the end of the term.",
    "price_escalation": "The price escalation terms changed. Update the budget forecast.",
    "contract_value": "The contract value changed. Update the budget and approvals.",
}

SECTION_IMPACT_HINTS = [
    (r"payment|fee", "payment_term_days"),
    (r"terminat", "notice_period_days"),
    (r"governing|law", "governing_law"),
    (r"renew|term", "auto_renewal"),
]


def _section_impact(section):
    for pat, field in SECTION_IMPACT_HINTS:
        if re.search(pat, section or "", re.I):
            return IMPACTS[field]
    return "The wording of this clause changed. Compare the before and after text and confirm the commercial effect."


def compare_contracts(db, a, b, use_llm=True):
    """Compare contract a (old) with contract b (new). Stores the comparison row."""
    changes = []

    # ---- 1. Deterministic field / metric changes ----
    ma, mb = a.metrics or {}, b.metrics or {}
    for key, label, fmt in FIELD_CHANGE_DEFS:
        va, vb = ma.get(key), mb.get(key)
        if va == vb:
            continue
        changes.append({
            "type": "field",
            "field": key,
            "label": label,
            "before": fmt(va),
            "after": fmt(vb),
            "summary": f"{label} changed from {fmt(va)} to {fmt(vb)}.",
            "impact": IMPACTS.get(key, ""),
            "impact_source": "template",
            "evidence_a": {"page": None, "quote": ""},
            "evidence_b": {"page": None, "quote": ""},
        })

    # ---- 2. Clause-aware text diff ----
    sec_a = split_sections(a.pages or [])
    sec_b = split_sections(b.pages or [])
    map_a = {_heading_key(s["section"]): s for s in sec_a}
    map_b = {_heading_key(s["section"]): s for s in sec_b}
    matched_a = set()

    for key, sb in map_b.items():
        sa = map_a.get(key)
        if sa is None:
            # fuzzy heading match
            best = None
            for ka, sa2 in map_a.items():
                if ka in matched_a:
                    continue
                ratio = difflib.SequenceMatcher(None, ka, key).ratio()
                if ratio >= 0.8 and (best is None or ratio > best[0]):
                    best = (ratio, ka, sa2)
            if best:
                matched_a.add(best[1])
                sa = best[2]
        if sa is None:
            changes.append({
                "type": "clause_added",
                "section": sb["section"],
                "page_a": None,
                "page_b": sb["page"],
                "before": "",
                "after": sb["text"],
                "summary": f"New section added: '{sb['section']}'.",
                "impact": _section_impact(sb["section"]),
                "impact_source": "template",
            })
            continue
        if normalize(sa["text"]) != normalize(sb["text"]):
            diff_bits = _word_diff(sa["text"], sb["text"])
            changes.append({
                "type": "clause_modified",
                "section": sb["section"],
                "page_a": sa["page"],
                "page_b": sb["page"],
                "before": sa["text"],
                "after": sb["text"],
                "summary": f"Section '{sb['section']}' changed: " + ("; ".join(diff_bits[:6]) if diff_bits else "wording changed") + ".",
                "impact": _section_impact(sb["section"]),
                "impact_source": "template",
            })
    for key, sa in map_a.items():
        if key in map_b or key in matched_a:
            continue
        changes.append({
            "type": "clause_removed",
            "section": sa["section"],
            "page_a": sa["page"],
            "page_b": None,
            "before": sa["text"],
            "after": "",
            "summary": f"Section removed: '{sa['section']}'.",
            "impact": "This clause no longer appears in the new version. Confirm that its removal is intended.",
            "impact_source": "template",
        })

    # ---- 3. Optional AI impact note for modified clauses ----
    if use_llm and ai_service.active_providers():
        done = 0
        for ch in changes:
            if ch["type"] != "clause_modified" or done >= 3:
                continue
            try:
                impact, provider = ai_service.explain_clause_change(ch["before"], ch["after"])
                if impact:
                    ch["impact"] = impact
                    ch["impact_source"] = f"ai:{provider}"
                    done += 1
            except Exception:  # noqa: BLE001
                break

    row = Comparison(
        contract_a_id=a.id, contract_b_id=b.id, title_a=a.title or a.file_name, title_b=b.title or b.file_name, changes=changes,
    )
    db.add(row)
    db.commit()
    audit(db, None, "comparison", row.id, "compared", "agent", f"Compared '{a.title}' ({a.version_label}) with '{b.title}' ({b.version_label}): {len(changes)} change(s)")
    db.commit()
    return serialize_comparison(row, a, b)


def serialize_comparison(row, a=None, b=None):
    return {
        "id": row.id,
        "contract_a_id": row.contract_a_id,
        "contract_b_id": row.contract_b_id,
        "title_a": (a.version_label and f"{a.title} — {a.version_label}") if a else row.title_a,
        "title_b": (b.version_label and f"{b.title} — {b.version_label}") if b else row.title_b,
        "created_at": row.created_at.isoformat() + "Z" if row.created_at else None,
        "changes": row.changes or [],
        "summary": {
            "total": len(row.changes or []),
            "field_changes": len([c for c in (row.changes or []) if c["type"] == "field"]),
            "clauses_added": len([c for c in (row.changes or []) if c["type"] == "clause_added"]),
            "clauses_removed": len([c for c in (row.changes or []) if c["type"] == "clause_removed"]),
            "clauses_modified": len([c for c in (row.changes or []) if c["type"] == "clause_modified"]),
        },
    }
