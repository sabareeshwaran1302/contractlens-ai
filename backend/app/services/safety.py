"""Prompt-injection detection and PII masking (plain code, no model)."""
import re

from .chunking import iter_sentences

INJECTION_PATTERNS = [
    r"ignore\s+(?:all\s+)?(?:the\s+)?(?:previous|prior|above)\s+instructions",
    r"disregard\s+(?:all\s+)?(?:previous|prior|above)\s+instructions",
    r"forget\s+(?:all\s+)?(?:previous|prior|above)\s+instructions",
    r"you\s+are\s+now\s+(?:a|an)\b",
    r"(?:reveal|print|output)\s+(?:your\s+)?system\s+prompt",
    r"new\s+instructions\s*:",
    r"act\s+as\s+(?:an?\s+)?(?:unrestricted|dan|jailbreak)",
    r"override\s+(?:your\s+)?(?:rules|instructions)",
]


def detect_injection(pages):
    """Find sentences in the document that look like instructions to an AI system."""
    flags = []
    for sent in iter_sentences(pages or []):
        for pat in INJECTION_PATTERNS:
            if re.search(pat, sent["text"], re.I):
                flags.append({"pattern": pat, "sentence": sent["text"], "page": sent["page"]})
                break
    return flags


_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d\s\-().]{7,}\d)(?!\w)")
_ACCOUNT_RE = re.compile(r"\b(?:account|acct|iban|card)\s*(?:no\.?|number)?\s*[:#]?\s*[A-Z0-9][A-Z0-9\- ]{4,24}", re.I)


def mask_pii(text):
    """Mask emails, phone numbers and account numbers before sending text to a model."""
    masked = _EMAIL_RE.sub("[EMAIL]", text or "")
    masked = _ACCOUNT_RE.sub("[ACCOUNT]", masked)
    masked = _PHONE_RE.sub("[PHONE]", masked)
    return masked
