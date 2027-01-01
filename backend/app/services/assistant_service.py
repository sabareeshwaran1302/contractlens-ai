"""Evidence-backed Q&A: retrieval + grounded answers + citations + 'Not specified' behaviour.

With an LLM key: the model answers from retrieved passages and every citation is
verified by the deterministic verifier. Without a key (or on any failure): a
deterministic extractive answerer answers from verified fields, obligations and
source sentences. Both paths attach page-level citations.
"""
import re

from ..constants import FIELD_LABELS, NOT_SPECIFIED
from ..models import ChatMessage, Contract
from . import ai_service, verifier
from .chunking import iter_sentences
from .dates import format_date

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "of", "to", "in", "on", "for", "with", "and",
    "or", "at", "by", "from", "this", "that", "these", "those", "it", "its", "as", "what", "which", "who",
    "whom", "whose", "when", "where", "how", "why", "does", "do", "did", "can", "could", "should", "would",
    "will", "shall", "must", "my", "our", "your", "their", "there", "here", "any", "all", "each", "about",
    "into", "per", "if", "not", "no", "yes", "contract", "agreement", "document", "please", "tell", "me",
    "give", "show", "need", "needs", "have", "has", "had", "say", "says", "said", "mention", "mentioned",
    "according", "contain", "contains", "there", "they", "them", "other", "under", "then", "than", "also",
}

FIELD_INTENTS = [
    ("expiration_date", [r"\bexpir", r"end date", r"when does .* end", r"end of (?:the )?term", r"valid until", r"how long .* last"]),
    ("effective_date", [r"effective date", r"start date", r"when does .* (?:start|begin)", r"\bcommence"]),
    ("renewal_terms", [r"\brenew", r"auto-?renew"]),
    ("payment_terms", [r"\bpayment", r"\binvoice", r"\bnet\s?\d+", r"\bsalary", r"how much .* pay", r"when .* pay"]),
    ("termination_conditions", [r"\bterminat", r"\bcancel", r"\bexit\b", r"end the (?:contract|agreement)"]),
    ("notice_period", [r"notice period", r"how much notice", r"notice to (?:terminate|end)"]),
    ("governing_law", [r"governing law", r"jurisdiction", r"which law", r"which court"]),
    ("contract_value", [r"contract value", r"annual fee", r"total value", r"\bprice\b", r"\bcost\b", r"how much .* (?:fee|value|worth)"]),
    ("confidentiality_term", [r"survive", r"confidential.*(?:how long|last|survive)"]),
]


def _tokens(text):
    return [t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) >= 3 and t not in STOPWORDS]


def _stem(tok):
    for suf in ("ations", "ation", "ments", "ment", "ings", "ing", "ies", "es", "s"):
        if tok.endswith(suf) and len(tok) - len(suf) >= 3:
            return tok[: -len(suf)]
    return tok


def _stems(text):
    return {_stem(t) for t in _tokens(text)}


def _nf(message, provider="deterministic"):
    return {"answer": message, "citations": [], "grounded": False, "not_found": True, "provider": provider}


def _citation(contract, quote, page, section=""):
    res = verifier.verify_claim(quote, page, contract.pages or [])
    return {
        "contract_id": contract.id,
        "contract_title": contract.title,
        "page": res["page"] or page,
        "quote": quote,
        "section": section or "",
        "verified": res["status"] == "verified",
    }


def _field_sentence(contract, field):
    label = FIELD_LABELS.get(field.field_name, field.field_name)
    value = field.value
    if field.field_name == "renewal_terms":
        text = f"Renewal terms: {value}"
        m = contract.metrics or {}
        if m.get("auto_renewal") and m.get("renewal_notice_deadline"):
            text += f" Non-renewal notice is due by {format_date(m['renewal_notice_deadline'])}"
            if m.get("renewal_notice_days"):
                text += f" ({m['renewal_notice_days']} days before expiry)"
            text += "."
        return text
    if field.field_name in ("termination_conditions", "payment_terms", "confidentiality_term"):
        return f"{label}: {value}"
    return f"{label}: {value}."


def _field_answer(contracts, field_name):
    answers = []
    citations = []
    for c in contracts:
        f = next((x for x in c.fields if x.field_name == field_name), None)
        if f is None:
            continue
        if not (f.verified and f.review_status in ("auto", "approved") and f.value not in (NOT_SPECIFIED, "", None)):
            continue
        text = _field_sentence(c, f)
        if len(contracts) > 1:
            text = f"{c.title}: {text}"
        answers.append(text)
        citations.append(_citation(c, f.source_quote, f.page, f.section))
    if not answers:
        return None
    return {"answer": " ".join(answers), "citations": citations, "grounded": True, "not_found": False, "provider": "deterministic"}


def _fee_answer(contracts):
    for c in contracts:
        for s in iter_sentences(c.pages or []):
            t = s["text"]
            if re.search(r"early termination fee|termination fee|early termination charge|termination penalty", t, re.I):
                prefix = f"In {c.title}: " if len(contracts) > 1 else ""
                return {
                    "answer": prefix + f"An early-termination fee is stated: {t}",
                    "citations": [_citation(c, t, s["page"], s["section"])],
                    "grounded": True,
                    "not_found": False,
                    "provider": "deterministic",
                }
    return None


def _obligation_answer(contracts, question):
    q_stems = _stems(question)
    q_low = question.lower()
    scored = []
    mentioned_role = None
    for c in contracts:
        roles = [p.role for p in c.parties if p.role]
        mentioned = [r for r in roles if r.lower() in q_low]
        if mentioned:
            mentioned_role = mentioned[0]
        for ob in c.obligations:
            if ob.review_status == "rejected":
                continue
            if mentioned and not any(m.lower() in (ob.responsible_party or "").lower() for m in mentioned):
                continue
            text_stems = _stems((ob.title or "") + " " + (ob.description or ""))
            overlap = q_stems & text_stems
            score = len(overlap) + (1 if mentioned else 0)
            if overlap or mentioned:
                scored.append((score, len(overlap), c, ob))
    if not scored:
        return None
    scored.sort(key=lambda x: (-x[0], -x[1], x[3].id))
    best_overlap = scored[0][1]
    if best_overlap == 0 and not re.search(r"obligation|duty|duties|responsib", question, re.I):
        return None
    chosen = [x for x in scored if x[1] == best_overlap][:5]
    citations = [
        _citation(c, ob.source_quote, ob.page, ob.section) for (_, _, c, ob) in chosen if ob.source_quote
    ]
    if mentioned_role and len(chosen) > 1 and best_overlap == 0:
        titles = "; ".join(f'"{ob.title}"' for (_, _, _, ob) in chosen)
        answer = f"{mentioned_role} is responsible for: {titles}."
    elif len(chosen) == 1:
        _, _, c, ob = chosen[0]
        answer = f"{ob.title}. Responsible party: {ob.responsible_party or 'not identified'}. Timing: {ob.due_rule or 'no fixed deadline'}."
        if len(contracts) > 1:
            answer = f"{c.title}: {answer}"
    else:
        bits = []
        for _, _, c, ob in chosen:
            bits.append(f"{ob.title} ({ob.responsible_party or 'owner not identified'}; {ob.due_rule or 'no fixed deadline'})")
        answer = "Matching obligations: " + "; ".join(bits) + "."
    return {"answer": answer, "citations": citations, "grounded": True, "not_found": False, "provider": "deterministic"}


def _generic_answer(contracts, question):
    q_stems = _stems(question)
    if not q_stems:
        return _nf("Please ask a question about the contract.")
    best = None
    for c in contracts:
        for s in iter_sentences(c.pages or []):
            t_stems = _stems(s["text"])
            overlap = q_stems & t_stems
            if not overlap:
                continue
            if not any(len(o) >= 4 for o in overlap):
                continue
            score = len(overlap)
            if best is None or score > best[0]:
                best = (score, c, s)
    if best is None:
        return _nf("Not specified in the document. I could not find a verified statement that answers this question.")
    _, c, s = best
    answer = f'According to {c.title} (page {s["page"]}, {s["section"]}): "{s["text"]}"'
    return {
        "answer": answer,
        "citations": [_citation(c, s["text"], s["page"], s["section"])],
        "grounded": True,
        "not_found": False,
        "provider": "deterministic",
    }


def _deterministic_answer(contracts, question):
    q = question.lower().strip()

    if re.search(r"penalt|fee|charge|fine|cost", q) and re.search(r"terminat|early|exit|cancel", q):
        res = _fee_answer(contracts)
        if res:
            return res
        return _nf("Not specified in the document. No early-termination penalty or fee is stated.")

    for field, patterns in FIELD_INTENTS:
        if any(re.search(p, q) for p in patterns):
            # "how much" questions may be about value, not payment terms
            ans = _field_answer(contracts, field)
            if ans:
                return ans
            return _nf(f"Not specified in the document. No verified statement about the {FIELD_LABELS.get(field, field).lower()} was found.")

    if re.search(r"obligation|duties|duty|responsib|\bwho\b", q):
        ans = _obligation_answer(contracts, question)
        if ans:
            return ans
        return _nf("Not specified in the document. No obligation matching that question was found.")

    return _generic_answer(contracts, question)


# ---------------------------------------------------------------------------
# LLM path (only when a provider is configured)
# ---------------------------------------------------------------------------
def _retrieve_contexts(contracts, question, k=6):
    q_stems = _stems(question)
    scored = []
    for c in contracts:
        for s in iter_sentences(c.pages or []):
            overlap = q_stems & _stems(s["text"])
            if not overlap:
                continue
            scored.append((len(overlap), c, s))
    scored.sort(key=lambda x: -x[0])
    out = []
    for _, c, s in scored[:k]:
        out.append({"contract_title": c.title, "page": s["page"], "section": s["section"], "text": s["text"]})
    return out


def _find_contract(contracts, title):
    if title:
        t = str(title).lower()
        for c in contracts:
            if c.title.lower() in t or t in c.title.lower():
                return c
    if len(contracts) == 1:
        return contracts[0]
    return None


def _llm_answer(contracts, question):
    providers = ai_service.active_providers()
    if not providers:
        return None
    contexts = _retrieve_contexts(contracts, question, k=6)
    if not contexts:
        return None
    try:
        data, provider = ai_service.answer_question_llm(question, contexts, providers=providers)
    except Exception:  # noqa: BLE001
        return None
    answer = str(data.get("answer") or "").strip()
    if data.get("not_found"):
        return {
            "answer": answer or "Not specified in the document.",
            "citations": [],
            "grounded": True,
            "not_found": True,
            "provider": f"llm:{provider}",
        }
    citations = []
    for cit in data.get("citations") or []:
        if not isinstance(cit, dict):
            continue
        quote = str(cit.get("quote") or "")
        page = cit.get("page")
        c = _find_contract(contracts, cit.get("contract"))
        if not quote or not c:
            continue
        res = verifier.verify_claim(quote, page, c.pages or [])
        if res["status"] == "verified":
            citations.append({
                "contract_id": c.id, "contract_title": c.title, "page": res["page"],
                "quote": quote, "section": "", "verified": True,
            })
    if answer and citations:
        return {"answer": answer, "citations": citations, "grounded": True, "not_found": False, "provider": f"llm:{provider}"}
    return None


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def answer_question(db, question, contract_id=None, save=True):
    question = (question or "").strip()
    if not question:
        return _nf("Please type a question.")
    if contract_id:
        c = db.get(Contract, contract_id)
        contracts = [c] if c else []
    else:
        contracts = (
            db.query(Contract)
            .filter(Contract.analysis_status.in_(["done", "paused"]))
            .order_by(Contract.id)
            .all()
        )
    if not contracts:
        return _nf("No analyzed contracts yet. Upload a contract or load the sample contracts first.")

    result = _llm_answer(contracts, question)
    if result is None:
        result = _deterministic_answer(contracts, question)

    if save:
        db.add(ChatMessage(
            contract_id=contract_id or None,
            question=question,
            answer=result["answer"],
            citations=result["citations"],
            grounded=bool(result.get("grounded")),
            not_found=bool(result.get("not_found")),
            provider=result.get("provider") or "",
        ))
        db.commit()
    return result
