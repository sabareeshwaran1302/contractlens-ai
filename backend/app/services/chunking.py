"""Clause-aware chunking: splits a contract into sections, never mid-clause."""
import re

_SMALL_WORDS = {"and", "or", "of", "the", "to", "for", "a", "an", "in", "on", "by", "with"}
_HEADING_RE = re.compile(r"^\s*(?:SECTION\s+)?(\d+(?:\.\d+)*)\.?\s+([A-Za-z][A-Za-z0-9 &/\-,'()]{1,70})\s*$")


def _looks_like_heading(title: str) -> bool:
    if not title or len(title) > 72:
        return False
    if title.strip()[-1] in ".!?;,":
        return False
    words = [w for w in re.split(r"\s+", title.strip()) if w]
    if not words:
        return False
    for w in words:
        if w.lower() in _SMALL_WORDS:
            continue
        # Each meaningful word starts with a capital (title case or uppercase)
        if not re.match(r"^[A-Z0-9]", w):
            return False
    return True


def split_sections(pages: list[str]) -> list[dict]:
    """Return [{number, section, page, text}] for each clause/section in the document."""
    sections: list[dict] = []
    current = None
    for page_no, raw in enumerate(pages or [], start=1):
        for line in (raw or "").splitlines():
            text = line.strip()
            if not text:
                continue
            m = _HEADING_RE.match(text)
            upper_heading = bool(re.match(r"^[A-Z][A-Z0-9 &/\-,'()]{3,70}$", text)) and not text.endswith(".")
            if (m and _looks_like_heading(m.group(2))) or upper_heading:
                if current:
                    sections.append(current)
                if m and _looks_like_heading(m.group(2)):
                    number, label = m.group(1), f"{m.group(1)}. {m.group(2).strip()}"
                else:
                    number, label = "", text.strip()
                current = {"number": number, "section": label, "page": page_no, "lines": []}
            else:
                if current is None:
                    current = {"number": "", "section": "Preamble", "page": page_no, "lines": []}
                current["lines"].append(text)
    if current:
        sections.append(current)

    out = []
    for s in sections:
        body = " ".join(s["lines"]).strip()
        out.append({"number": s["number"], "section": s["section"], "page": s["page"], "text": body})
    return out


def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if not text:
        return []
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text) if p.strip()]
    # Re-join fragments split after common abbreviations (Pvt., Ltd., Inc., ...)
    abbrev = ("pvt.", "ltd.", "inc.", "co.", "corp.", "no.", "vs.", "st.")
    merged = []
    for part in parts:
        if merged and merged[-1].lower().endswith(abbrev):
            merged[-1] = merged[-1] + " " + part
        else:
            merged.append(part)
    return merged


def iter_sentences(pages: list[str]) -> list[dict]:
    """All sentences with their section and page, in document order."""
    result = []
    for sec in split_sections(pages):
        for sent in split_sentences(sec["text"]):
            result.append({"section": sec["section"], "page": sec["page"], "text": sent})
    return result
