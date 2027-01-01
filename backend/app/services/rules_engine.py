"""D2 - Code-decides / AI-explains rules engine. No model call happens here.

All objective judgements (deadline status, renewal window, risk flags, risk score,
obligation completeness, prompt-injection flags) are computed by this module in
plain Python from verified extracted values and the source text.
"""
import re
from datetime import date

from ..constants import FIELD_ORDER, NOT_SPECIFIED, SEVERITY_WEIGHTS
from .dates import add_days, parse_date, to_iso
from .safety import detect_injection
from .verifier import find_sentence

WORD_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "twenty-four": 24}


def _val(fields, name):
    v = (fields.get(name) or {}).get("value") or ""
    if not v or v == NOT_SPECIFIED:
        return ""
    return v


def _field_sent(fields, name):
    f = fields.get(name) or {}
    if f.get("found") and f.get("quote"):
        return {"text": f["quote"], "page": f.get("page"), "section": f.get("section", "")}
    return None


def _evidence(sentences, patterns, exclude=None):
    return find_sentence(sentences, patterns, exclude=exclude)


def _parse_money(text):
    m = re.search(r"(?:USD|INR|EUR|GBP|US\$)\s?([\d,]+(?:\.\d+)?)", text or "")
    if not m:
        return None, None
    amount = float(m.group(1).replace(",", ""))
    currency_m = re.search(r"(USD|INR|EUR|GBP|US\$)", text)
    currency = currency_m.group(1) if currency_m else ""
    if currency == "US$":
        currency = "USD"
    return amount, currency


def _annualize(amount, currency, text):
    if amount is None:
        return None
    low = (text or "").lower()
    if re.search(r"\bmonthly\b|\bper month\b|\beach calendar month\b", low):
        return amount * 12
    if re.search(r"\bquarterly\b|\bper quarter\b", low):
        return amount * 4
    if re.search(r"\bweekly\b|\bper week\b", low):
        return amount * 52
    return amount


def evaluate(contract_ctx, today=None):
    """Return {"metrics": {...}, "risks": [...], "verifier_stats": {...}}."""
    today = today or date.today()
    pages = contract_ctx.get("pages") or []
    sentences = contract_ctx.get("sentences") or []
    fields = contract_ctx.get("fields") or {}
    obligations = contract_ctx.get("obligations") or []
    full_text = "\n".join(pages)

    metrics = {}

    # --- Dates ---
    eff = parse_date(_val(fields, "effective_date"))
    exp = parse_date(_val(fields, "expiration_date"))
    metrics["effective_date"] = to_iso(eff)
    metrics["expiration_date"] = to_iso(exp)

    # --- Renewal ---
    renewal_text = _val(fields, "renewal_terms")
    auto_renewal = bool(re.search(r"automatic(?:ally)?\s+renew|auto-?renew|shall\s+renew|successive", renewal_text, re.I))
    renewal_notice_days = None
    renewal_term_months = None
    m = re.search(r"(\d+)\s+days?\s+(?:before|prior)", renewal_text, re.I)
    if m:
        renewal_notice_days = int(m.group(1))
    else:
        m = re.search(r"(\d+)\s+days?\s+(?:written\s+)?notice", renewal_text, re.I)
        if m:
            renewal_notice_days = int(m.group(1))
    m = re.search(r"(\d+)[- ]month", renewal_text, re.I)
    if m:
        renewal_term_months = int(m.group(1))
    metrics["auto_renewal"] = auto_renewal
    metrics["renewal_notice_days"] = renewal_notice_days
    metrics["renewal_term_months"] = renewal_term_months
    renewal_deadline = None
    if auto_renewal and exp and renewal_notice_days is not None:
        renewal_deadline = add_days(to_iso(exp), -renewal_notice_days)
    metrics["renewal_notice_deadline"] = renewal_deadline

    # --- Payment ---
    pay_text = _val(fields, "payment_terms")
    payment_term_days = None
    m = re.search(r"net\s*(\d+)", pay_text, re.I)
    if not m:
        m = re.search(r"(?:within|payable within)\s+(\d+)\s+days", pay_text, re.I)
    if m:
        payment_term_days = int(m.group(1))
    metrics["payment_term_days"] = payment_term_days

    # --- Termination notice period ---
    notice_text = _val(fields, "notice_period")
    notice_period_days = None
    m = re.search(r"(\d+|one|two|three|six|twelve)\s*(day|days|month|months)", notice_text, re.I)
    if m:
        qty = m.group(1).lower()
        qty = int(qty) if qty.isdigit() else WORD_NUMBERS.get(qty, 0)
        unit = m.group(2).lower()
        notice_period_days = qty * 30 if unit.startswith("month") else qty
    metrics["notice_period_days"] = notice_period_days

    # --- Early termination fee ---
    fee_sent = _evidence(sentences, [r"early termination fee|termination fee|termination charge"])
    fee_amount, fee_currency = (None, None)
    if fee_sent:
        fee_amount, fee_currency = _parse_money(fee_sent["text"])
    metrics["early_termination_fee"] = (
        f"{fee_currency} {int(fee_amount):,}" if fee_amount is not None and fee_currency else None
    )

    # --- Price escalation ---
    esc_sent = _evidence(sentences, [r"increase\s+the\s+fees?\s+by|price\s+escalation|escalat\w+\s+by"])
    escalation = None
    if esc_sent:
        m = re.search(r"(\d+(?:\.\d+)?)\s*%", esc_sent["text"])
        pct = m.group(1) if m else "an indexed"
        escalation = f"{pct}% per year"
    metrics["price_escalation"] = escalation

    # --- Governing law ---
    metrics["governing_law"] = _val(fields, "governing_law") or None
    metrics["contract_value"] = _val(fields, "contract_value") or None
    metrics["confidentiality_term"] = _val(fields, "confidentiality_term") or None

    amount, currency = _parse_money(_val(fields, "contract_value"))
    annual_value = _annualize(amount, currency, _val(fields, "contract_value"))
    metrics["value_amount"] = amount
    metrics["currency"] = currency
    metrics["annual_value"] = annual_value

    # --- Days to expiry (computed from today's date) ---
    if exp:
        metrics["days_to_expiry"] = (exp - today).days
    else:
        metrics["days_to_expiry"] = None

    # --- Injection flags ---
    injections = detect_injection(pages)
    metrics["injection_flags"] = injections

    risks = []

    def add(rule_id, severity, title, explanation, sent=None, question="", quote="", page=None):
        if sent is not None:
            quote = sent["text"]
            page = sent["page"]
        risks.append({
            "rule_id": rule_id,
            "severity": severity,
            "title": title,
            "explanation": explanation,
            "source_quote": quote,
            "page": page,
            "suggested_question": question,
        })

    # R01 auto-renewal
    if auto_renewal:
        sent = _evidence(sentences, [r"automatic(?:ally)?\s+renew|auto-?renew|shall\s+renew|successive"]) or _field_sent(fields, "renewal_terms")
        extra = ""
        if renewal_deadline:
            extra = f" A non-renewal notice is due by {renewal_deadline} ({renewal_notice_days} days before expiry)."
        add(
            "R01_AUTO_RENEWAL", "medium", "Auto-renewal clause present",
            "The contract renews automatically unless notice is given in time." + extra,
            sent, "Do we want to renew this contract, and who owns the renewal notice date?",
        )

    # R02 renewal notice window passed
    if auto_renewal and renewal_deadline:
        dl = parse_date(renewal_deadline)
        if dl and dl < today:
            sent = _evidence(sentences, [r"automatic(?:ally)?\s+renew|auto-?renew|shall\s+renew|successive"]) or _field_sent(fields, "renewal_terms")
            days_over = (today - dl).days
            add(
                "R02_RENEWAL_NOTICE_PASSED", "high", "Renewal notice window has passed",
                f"The deadline to give notice of non-renewal was {renewal_deadline} ({days_over} days ago). "
                "The contract has likely auto-renewed. Confirm the status with the other party before the next renewal date.",
                sent, "Has the contract already renewed, and do we accept another term?",
            )

    # R03 long payment term
    if payment_term_days is not None and payment_term_days > 60:
        sent = _evidence(sentences, [r"\bnet\s*\d+", r"payment terms"])
        add(
            "R03_LONG_PAYMENT_TERM", "medium", f"Long payment term (Net {payment_term_days})",
            f"Invoices are payable {payment_term_days} days after receipt. This is longer than the usual 30-60 day term and affects cash flow.",
            sent, "Can we negotiate a shorter payment term, for example Net 45?",
        )

    # R04 early termination fee
    if fee_sent and fee_amount is not None:
        label = f"{fee_currency} {int(fee_amount):,}"
        add(
            "R04_EARLY_TERMINATION_FEE", "high", f"Early-termination fee ({label})",
            f"Ending the contract early costs {label}. This is a significant exit cost and needs a business decision.",
            fee_sent, f"Are we prepared to pay {label} if we terminate early?",
        )

    # R05 long termination notice
    if notice_period_days is not None and notice_period_days >= 60:
        sent = _evidence(sentences, [r"terminate.*notice|notice.*terminate"])
        add(
            "R05_LONG_NOTICE_PERIOD", "medium", f"Long termination notice period ({notice_period_days} days)",
            f"Either party must give {notice_period_days} days of notice to end the contract for convenience. Diarise the last day to give notice.",
            sent, "Do we need a shorter termination notice period?",
        )

    # R06 price escalation
    if esc_sent:
        add(
            "R06_PRICE_ESCALATION", "medium", f"Automatic price escalation ({escalation})",
            "The contract allows the vendor to raise the price automatically. Budgets should include this increase.",
            esc_sent, "Is the price increase capped, and is it agreed for the next renewal?",
        )

    # R07 unlimited liability
    sent = _evidence(sentences, [r"unlimited liability|without (?:any )?limit(?:ation)? on liability|no cap on liability"])
    if sent:
        add(
            "R07_UNLIMITED_LIABILITY", "high", "Unlimited liability exposure",
            "The contract appears to allow unlimited liability. This can create an uncapped financial exposure.",
            sent, "Should liability be capped at a multiple of the fees paid?",
        )

    # R08 restrictive covenant / non-compete
    sent = _evidence(sentences, [r"non-?compet|non-?solicit|shall not .*compet|competing business"])
    if sent:
        add(
            "R08_RESTRICTIVE_COVENANT", "high", "Restrictive covenant (non-compete) needs legal review",
            "The contract contains a restrictive covenant that limits future activities. Such clauses are often limited by local law. A qualified lawyer should review it.",
            sent, "Is this restrictive covenant enforceable, and is its scope acceptable?",
        )

    # R09 missing governing law
    if not metrics["governing_law"]:
        add(
            "R09_MISSING_GOVERNING_LAW", "medium", "No governing law specified",
            "No governing-law clause was found. It is unclear which law applies if a dispute arises.",
            None, "Which law and courts should govern this contract?",
        )

    # R10 no expiration date
    if not exp:
        sent = _evidence(sentences, [r"no fixed expiration|continues until terminated|perpetual|indefinite|no expiry"])
        add(
            "R10_NO_EXPIRATION_DATE", "medium", "No fixed expiration date",
            "The contract has no end date. This is an open-ended commitment that continues until someone terminates it.",
            sent, "Should this contract get an end date or a review date?",
        )

    # R11 missing renewal terms
    if not renewal_text:
        add(
            "R11_MISSING_RENEWAL_TERMS", "low", "Renewal terms not stated",
            "The contract does not say what happens at the end of the term.",
            None, "What should happen at the end of the term?",
        )

    # R12 missing payment terms
    if not pay_text:
        add(
            "R12_MISSING_PAYMENT_TERMS", "low", "Payment terms not stated",
            "No payment terms were found. This is expected for a non-commercial agreement, but confirm it is not missing.",
            None, "Does this agreement need payment terms?",
        )

    # R13 prompt injection
    if injections:
        first = injections[0]
        add(
            "R13_PROMPT_INJECTION", "high", "Instruction-like text found inside the document",
            "A sentence in the document looks like an instruction to an AI system (for example 'ignore previous instructions'). It was treated as plain text and never followed.",
            None, "Is this text part of the real contract or injected content?", quote=first["sentence"], page=first["page"],
        )

    # --- Risk score (code) ---
    score = 0
    for r in risks:
        score += SEVERITY_WEIGHTS.get(r["severity"], 0)
    metrics["risk_score"] = min(score, 100)
    metrics["risk_level"] = "High" if score >= 50 else ("Medium" if score >= 20 else ("Low" if score > 0 else "None"))

    # --- Obligation completeness (code) ---
    for ob in obligations:
        issues = []
        if not (ob.get("responsible_party") or "").strip():
            issues.append("no responsible party")
        if not (ob.get("due_rule") or "").strip() and not ob.get("due_date"):
            issues.append("no timing or deadline")
        ob["completeness"] = "complete" if not issues else "incomplete"
        ob["completeness_note"] = "; ".join(issues)
        ob["needs_review"] = bool(issues)

    return {"metrics": metrics, "risks": risks, "injection_flags": injections}


def compute_risk_score(risks):
    score = 0
    for r in risks:
        if (r.review_status if hasattr(r, "review_status") else r.get("review_status")) == "rejected":
            continue
        sev = r.severity if hasattr(r, "severity") else r.get("severity")
        score += SEVERITY_WEIGHTS.get(sev, 0)
    return min(score, 100)


def risk_level(score):
    return "High" if score >= 50 else ("Medium" if score >= 20 else ("Low" if score > 0 else "None"))
