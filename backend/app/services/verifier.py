"""D1 - Deterministic evidence verifier. No model call happens in this module.

Every claim (quote + page) is located in the extracted source text by plain Python.
- found verbatim on the claimed page            -> verified
- found on another page / paraphrased           -> needs_review (not shown as a fact)
- not found at all                              -> refused (dropped, logged)
"""
import difflib
import re
import unicodedata

VERIFIED_THRESHOLD = 0.96
REVIEW_THRESHOLD = 0.68


def normalize(text: str) -> str:
    if not text:
        return ""
    t = unicodedata.normalize("NFKD", str(text))
    t = (
        t.replace("’", "'")
        .replace("‘", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("–", "-")
        .replace("—", "-")
        .replace("\u00a0", " ")
    )
    t = t.lower()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _matched_chars(quote: str, text: str) -> int:
    """Total characters of `quote` covered by up to 3 longest common substrings of `text`."""
    total = 0
    parts = [(0, len(quote))]
    for _ in range(3):
        best = None
        for start, end in parts:
            seg = quote[start:end]
            if len(seg) < 4:
                continue
            sm = difflib.SequenceMatcher(None, seg, text, autojunk=False)
            m = sm.find_longest_match(0, len(seg), 0, len(text))
            if m.size >= 4 and (best is None or m.size > best[0]):
                best = (m.size, start + m.a, start + m.a + m.size)
        if not best:
            break
        size, gs, ge = best
        total += size
        new_parts = []
        for start, end in parts:
            if end <= gs or start >= ge:
                new_parts.append((start, end))
            else:
                if start < gs:
                    new_parts.append((start, gs))
                if end > ge:
                    new_parts.append((ge, end))
        parts = new_parts
    return total


def similarity(quote_norm: str, text_norm: str) -> float:
    if not quote_norm or not text_norm:
        return 0.0
    if quote_norm in text_norm:
        return 1.0
    matched = _matched_chars(quote_norm, text_norm)
    return min(round(matched / len(quote_norm), 4), 0.99)


def verify_claim(quote, claimed_page, pages) -> dict:
    """Locate a quote in the source pages. Returns status/page/similarity/note."""
    nq = normalize(quote)
    if not nq:
        return {"status": "missing", "page": None, "similarity": 0, "note": "No supporting quote was provided."}
    n_pages = [normalize(p) for p in (pages or [])]
    if not n_pages:
        return {"status": "refused", "page": None, "similarity": 0, "note": "The document has no extractable text."}

    claimed = claimed_page if isinstance(claimed_page, int) and 1 <= claimed_page <= len(n_pages) else None

    if claimed:
        sim = similarity(nq, n_pages[claimed - 1])
        if sim >= VERIFIED_THRESHOLD:
            return {
                "status": "verified",
                "page": claimed,
                "similarity": int(round(sim * 100)),
                "note": f"Quote found verbatim on page {claimed}.",
            }

    claimed_sim = similarity(nq, n_pages[claimed - 1]) if claimed else 0.0
    best_page, best_sim = None, 0.0
    for idx, page_norm in enumerate(n_pages, start=1):
        if idx == claimed:
            continue
        sim = similarity(nq, page_norm)
        if sim > best_sim:
            best_page, best_sim = idx, sim

    if best_sim >= VERIFIED_THRESHOLD:
        return {
            "status": "needs_review",
            "page": best_page,
            "similarity": int(round(best_sim * 100)),
            "note": f"Quote text is on page {best_page}, not page {claimed} as claimed. Page corrected; needs human review.",
        }

    if claimed_sim >= REVIEW_THRESHOLD or best_sim >= REVIEW_THRESHOLD:
        if claimed_sim >= best_sim:
            page, sim_val = claimed, claimed_sim
            note = f"Quote is paraphrased, not verbatim (similarity {int(round(sim_val * 100))}%). Downgraded to needs review."
        else:
            page, sim_val = best_page, best_sim
            note = f"Quote is paraphrased and closer to page {page} than the claimed page {claimed}. Downgraded to needs review."
        return {"status": "needs_review", "page": page, "similarity": int(round(sim_val * 100)), "note": note}

    return {
        "status": "refused",
        "page": None,
        "similarity": int(round(max(best_sim, claimed_sim) * 100)),
        "note": "Quote not found in the source document. Claim refused and not shown as a fact.",
    }


def find_sentence(sentences, patterns, exclude=None, require=None):
    """Return the first sentence matching any pattern. Deterministic evidence lookup."""
    for sent in sentences:
        text = sent["text"]
        if exclude and any(re.search(p, text, re.I) for p in exclude):
            continue
        if require and not all(re.search(p, text, re.I) for p in require):
            continue
        if any(re.search(p, text, re.I) for p in patterns):
            return sent
    return None


def sentences_with(pages, pattern, flags=re.I):
    """All sentences in the document matching a regex, with page numbers."""
    from .chunking import iter_sentences

    out = []
    for sent in iter_sentences(pages or []):
        if re.search(pattern, sent["text"], flags):
            out.append(sent)
    return out
