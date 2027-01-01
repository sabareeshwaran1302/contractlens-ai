"""Deterministic (no-LLM) contract extractor. Always available, fully offline.

It reads structured business contracts sentence by sentence and returns the same
payload shape as the LLM extractor, so both go through the same verifier and
rules engine. A quote is always a verbatim sentence from the source.
"""
import re

from ..constants import FIELD_ORDER, NOT_SPECIFIED
from .chunking import iter_sentences
from .dates import DATE_PATTERN, parse_date
from .verifier import find_sentence

ROLE_SKIP = {"agreement", "services", "effective date", "term", "party", "parties", "exhibit a"}
PARTY_ROLE_RE = re.compile(r"([A-Z][A-Za-z0-9&.,'\- ]{1,70}?)\s*\((?:the\s+|each\s+a\s+)?[\"“]([^\"”]+)[\"”]\)")

OBLIGATION_MODAL_RE = re.compile(r"\b(?:shall|must|will)\b|\bagrees?\s+to\b", re.I)
SECTION_SKIP_RE = re.compile(r"\b(governing law|term|renewal|purpose|exclusions|definitions|entire agreement|notices)\b", re.I)

CUT_PATTERNS = [
    r"\s+to\s+(?:the\s+)?(?:Customer|Vendor|Employer|Employee|Party A|Party B|other party|other parties)\b",
    r"\s+within\b",
    r"\s+on the\s+\d",
    r"\s+by\s+(?:\d{1,2}(?:st|nd|rd|th)?\s+[A-Z][a-z]+\s+\d{4})",
    r"\s+during\b",
    r"\s+after\b",
    r"\s+using\b",
    r"\s+in accordance\b",
    r"\s+and shall\b",
    r"\s+unless\b",
    r"\s+without\b",
    r"\s+in advance\b",
]


def _result(sent, value):
    return {"value": value, "quote": sent["text"], "page": sent["page"], "section": sent["section"]}


def _first_date_sentence(sentences, patterns, exclude=None):
    for sent in sentences:
        text = sent["text"]
        if exclude and any(re.search(p, text, re.I) for p in exclude):
            continue
        if any(re.search(p, text, re.I) for p in patterns):
            m = re.search(DATE_PATTERN, text, re.I)
            if m:
                return sent, m.group(0)
    return None, None


def extract_title(pages):
    if not pages:
        return "Untitled contract"
    for line in (pages[0] or "").splitlines():
        line = line.strip()
        if not line or re.fullmatch(r"(?i)page\s+\d+(\s+of\s+\d+)?", line):
            continue
        line = re.sub(r"^(?:section\s+)?\d+(?:\.\d+)*\.?\s+", "", line)
        line = re.sub(r"\s+", " ", line).strip(" :-")
        if len(line) >= 4:
            return line.title()[:120]
    return "Untitled contract"


def classify_contract(text_low):
    if "non-disclosure" in text_low or "non disclosure" in text_low or "confidentiality agreement" in text_low:
        return "NDA"
    if "employment agreement" in text_low or "employee" in text_low:
        return "Employment"
    if "master services agreement" in text_low or "saas" in text_low or "subscription" in text_low:
        return "SaaS / Services"
    if "lease" in text_low:
        return "Lease"
    if "license" in text_low or "licence" in text_low:
        return "License"
    if "purchase" in text_low or "supply" in text_low:
        return "Purchase / Supply"
    return "Business contract"


def extract_parties(sentences):
    parties = []
    seen = set()
    for sent in sentences:
        text = sent["text"]
        for m in PARTY_ROLE_RE.finditer(text):
            name = m.group(1).strip(" ,")
            role = m.group(2).strip()
            if role.lower() in ROLE_SKIP or "agreement" in role.lower() or "date" in role.lower():
                continue
            # Trim words that belong to the sentence, not the party name
            for prefix in ("and ", "between ", "This ", "The "):
                if name.startswith(prefix):
                    name = name[len(prefix):].strip()
            name = re.sub(r"\s+", " ", name)
            if len(name) < 2 or len(name) > 80:
                continue
            key = (name.lower(), role.lower())
            if key in seen:
                continue
            seen.add(key)
            parties.append({
                "name": name,
                "role": role,
                "quote": text,
                "page": sent["page"],
            })
    return parties


def extract_fields(sentences):
    fields = {name: {"value": NOT_SPECIFIED, "quote": "", "page": None, "section": "", "found": False} for name in FIELD_ORDER}

    def put(name, value, sent):
        fields[name] = {"value": value, "quote": sent["text"], "page": sent["page"], "section": sent["section"], "found": True}

    # Effective date
    sent, matched = _first_date_sentence(
        sentences,
        [r"effective\s+(?:as\s+of|date|from|on)", r"commencement date", r"entered into\b.*\beffective"],
    )
    if sent:
        put("effective_date", matched, sent)

    # Expiration date
    sent, matched = _first_date_sentence(
        sentences,
        [r"\bexpires?\b", r"expiration date", r"expiry date", r"\bend(?:s)? on\b", r"terminate on"],
        exclude=[r"no fixed expiration", r"no expiry"],
    )
    if sent:
        put("expiration_date", matched, sent)

    # Renewal terms
    sent = find_sentence(sentences, [r"\brenew"], exclude=[r"non-compete"])
    if sent:
        put("renewal_terms", sent["text"], sent)

    # Payment terms (strong patterns only)
    sent = find_sentence(
        sentences,
        [r"payment terms", r"\bnet\s*\d+", r"paid on the \d+", r"\bpay\b.*\bon the \d+(?:st|nd|rd|th) day", r"payable within"],
    )
    if sent:
        put("payment_terms", sent["text"], sent)

    # Termination conditions
    sent = find_sentence(sentences, [r"\bterminate\b"])
    if sent:
        put("termination_conditions", sent["text"], sent)

    # Termination notice period
    for s in sentences:
        text = s["text"]
        if re.search(r"\brenew", text, re.I):
            continue
        if re.search(r"notice", text, re.I) and re.search(r"\bterminat", text, re.I):
            m = re.search(r"(\d+|one|two|three|six|twelve)\s*(days?|months?)", text, re.I)
            if m:
                put("notice_period", m.group(0).strip(), s)
                break
    if not fields["notice_period"]["found"]:
        for s in sentences:
            text = s["text"]
            if re.search(r"\brenew", text, re.I):
                continue
            m = re.search(r"(\d+)\s*(days?|months?)\s+(?:prior\s+)?(?:written\s+)?notice", text, re.I)
            if m and not re.search(r"\bterminat", text, re.I):
                continue
            if m:
                put("notice_period", m.group(0).strip(), s)
                break

    # Governing law
    sent = find_sentence(sentences, [r"governed by", r"governing law", r"laws of"])
    if sent:
        m = re.search(r"(?:governed by|governing law(?: shall be)?(?: is)?)\s*(?:the\s+)?laws?\s+of\s+(?:the\s+)?([^,.;]+)", sent["text"], re.I)
        value = m.group(1).strip() if m else sent["text"]
        put("governing_law", value, sent)

    # Contract value
    for s in sentences:
        text = s["text"]
        if re.search(r"\b(fee|salary|value|price|compensation|amount|consideration)\b", text, re.I):
            m = re.search(r"(?:USD|INR|EUR|GBP)\s?\d{1,3}(?:,\d{3})*(?:\.\d+)?", text)
            if m:
                amount = re.sub(r"\s+", " ", m.group(0))
                period = ""
                low = text.lower()
                if re.search(r"\bmonthly\b|\bper month\b|\beach calendar month\b", low):
                    period = " per month"
                elif re.search(r"\bannual(?:ly)?\b|\bper year\b|\beach year\b|\bper annum\b", low):
                    period = " per year"
                elif re.search(r"\bquarterly\b|\bper quarter\b", low):
                    period = " per quarter"
                put("contract_value", amount + period, s)
                break

    # Confidentiality survival
    sent = find_sentence(sentences, [r"\bsurvive"])
    if sent:
        put("confidentiality_term", sent["text"], sent)

    return fields


def _responsible(sentences, text, parties):
    low = text.lower()
    if re.search(r"\beach (?:of the )?part(?:y|ies)\b", low) or re.search(r"\bthe parties\b", low):
        return "Each Party", "Both Parties"
    if re.search(r"\beither party\b", low):
        return "Either Party", "Both Parties"
    if re.search(r"\bneither party\b", low):
        return "Neither Party", "Both Parties"
    best = None
    for p in parties:
        role = (p.get("role") or "").strip()
        if not role:
            continue
        m = re.search(r"\b" + re.escape(role.lower()) + r"\b", low)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), role)
    if best:
        role = best[1]
        others = [p.get("role") for p in parties if p.get("role") and p.get("role") != role]
        return role, (others[0] if len(others) >= 1 else "")
    for p in parties:
        name = (p.get("name") or "").lower()
        if name and name in low:
            role = p.get("role") or p.get("name")
            others = [q.get("role") for q in parties if q.get("role") and q.get("role") != role]
            return role, (others[0] if others else "")
    return "", ""


def _build_title(sentence):
    m = re.search(r"\b(?:shall|must|will|agrees?\s+to)\b\s+(.+)", sentence, re.I)
    if not m:
        return sentence[:90]
    clause = m.group(1).strip()
    end = len(clause)
    for pat in CUT_PATTERNS:
        mm = re.search(pat, clause, re.I)
        if mm:
            end = min(end, mm.start())
    clause = clause[:end].strip(" ,.;:")
    words = clause.split()
    if len(words) > 10:
        clause = " ".join(words[:10])
    neg = False
    if re.match(r"(?i)^not\b", clause):
        neg = True
        clause = re.sub(r"(?i)^not\s*,?\s*", "", clause)
    if re.match(r"(?i)^(neither|no)\s+party\b", sentence.strip()):
        neg = True
    title = clause[:1].upper() + clause[1:]
    if neg:
        title = "Must not " + (title[:1].lower() + title[1:])
    return title[:90].strip()


def _extract_due(sentence):
    due_rule, due_date, frequency = "", None, ""

    m = re.search(r"within\s+(\d+)\s+(?:business\s+)?days?\s+(?:after|of|from)\s+([^.,;]+)", sentence, re.I)
    if m:
        due_rule = m.group(0).strip()
        tail = m.group(0).lower()
        if "quarter" in tail:
            frequency = "Quarterly"
        elif "month" in tail:
            frequency = "Monthly"
        elif "year" in tail or "anniversar" in tail:
            frequency = "Annual"
        elif "request" in tail or "receipt" in tail:
            frequency = "On request"
        else:
            frequency = "Event-based"
    if not due_rule:
        m = re.search(r"on the\s+(\d+)(?:st|nd|rd|th)?\s+day of each\s+(?:calendar\s+)?(month|quarter|year)", sentence, re.I)
        if m:
            due_rule = m.group(0)
            frequency = {"month": "Monthly", "quarter": "Quarterly", "year": "Annual"}[m.group(2).lower()]
    if not due_rule:
        m = re.search(r"\bby\s+(" + DATE_PATTERN + r")", sentence, re.I)
        if m:
            d = parse_date(m.group(1))
            if d:
                due_date = d.isoformat()
                due_rule = "by " + m.group(1)
                frequency = "One-time"
    if not due_rule:
        m = re.search(r"at least\s+(\d+)\s+(?:days?|months?)\s+(?:prior\s+)?(?:written\s+)?notice\s+before\s+([^.,;]+)", sentence, re.I)
        if m:
            due_rule = m.group(0).strip()
            frequency = "On notice"
    if not due_rule:
        m = re.search(r"on each anniversary of the Effective Date", sentence, re.I)
        if m:
            due_rule = m.group(0)
            frequency = "Annual"
    if not due_rule and re.search(r"\bannually\b", sentence, re.I):
        due_rule = "annually"
        frequency = "Annual"
    return due_rule, due_date, frequency


def extract_obligations(sentences, parties):
    obligations = []
    seen = set()
    for sent in sentences:
        text = sent["text"]
        if SECTION_SKIP_RE.search(sent["section"] or ""):
            continue
        if not OBLIGATION_MODAL_RE.search(text):
            continue
        if re.search(r"\brenew", text, re.I):
            continue
        if re.search(r"\bgoverned by\b|\bjurisdiction\b", text, re.I):
            continue
        # Split on "and shall/must" so one sentence can give two duties
        parts = re.split(r"(?i)\s+and\s+(?=(?:shall|must|will)\b)", text)
        subj_m = re.match(r"^(.*?)\b(?:shall|must|will|agrees?\s+to)\b", text, re.I)
        subject = (subj_m.group(1).strip() + " ") if subj_m else ""
        for raw_part in parts:
            part = raw_part.strip()
            if not part or not OBLIGATION_MODAL_RE.search(part):
                continue
            if part != text and OBLIGATION_MODAL_RE.match(part) and subject:
                # The split part lost its subject: put the subject back
                part = subject + part[0].lower() + part[1:]
            key = part.lower()[:120]
            if key in seen:
                continue
            seen.add(key)
            responsible, beneficiary = _responsible(sentences, part, parties)
            due_rule, due_date, frequency = _extract_due(part)
            obligations.append({
                "title": _build_title(part),
                "description": part,
                "responsible_party": responsible,
                "beneficiary": beneficiary,
                "due_date": due_date,
                "due_rule": due_rule,
                "frequency": frequency,
                "quote": text,
                "page": sent["page"],
                "section": sent["section"],
            })
    return obligations


def build_deterministic_summary(parties, fields, obligations, risks):
    fd = lambda name: (fields.get(name) or {}).get("value") or NOT_SPECIFIED
    party_bits = [f"{p['role']} ({p['name']})" for p in parties]
    who = " and ".join(party_bits) if party_bits else "the parties"
    bits = [f"Contract between {who}."]
    if fd("effective_date") != NOT_SPECIFIED:
        bits.append(f"Effective from {fd('effective_date')}.")
    if fd("expiration_date") != NOT_SPECIFIED:
        bits.append(f"Expires on {fd('expiration_date')}.")
    else:
        bits.append("No fixed expiration date was found.")
    if "renew" in fd("renewal_terms").lower():
        bits.append("The contract contains a renewal clause (see Renewal terms).")
    if "net " in fd("payment_terms").lower():
        m = re.search(r"net\s*\d+\s*days?", fd("payment_terms"), re.I)
        if m:
            bits.append(f"Payment terms: {m.group(0)}.")
    if fd("termination_conditions") != NOT_SPECIFIED:
        bits.append("Termination conditions are stated in the contract.")
    bits.append(f"The agent found {len(obligations)} obligations and {len(risks)} items for review.")
    return " ".join(bits)


def extract(pages):
    """Run the full deterministic extraction on extracted pages."""
    pages = pages or []
    sentences = iter_sentences(pages)
    full_text = "\n".join(pages)
    text_low = full_text.lower()
    parties = extract_parties(sentences)
    fields = extract_fields(sentences)
    obligations = extract_obligations(sentences, parties)
    category = classify_contract(text_low)
    return {
        "title": extract_title(pages),
        "category": category,
        "parties": parties,
        "fields": fields,
        "obligations": obligations,
    }
