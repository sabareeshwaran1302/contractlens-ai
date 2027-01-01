"""Debug helper: print deterministic extraction + rules for each sample PDF."""
import sys
from datetime import date
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from app.services import pdf_service, extractor_deterministic, rules_engine  # noqa: E402
from app.services.chunking import iter_sentences  # noqa: E402


def main():
    for pdf in sorted((BACKEND / "samples" / "pdf").glob("*.pdf")):
        pages = pdf_service.extract_pages(pdf.read_bytes())
        payload = extractor_deterministic.extract(pages)
        print("=" * 90)
        print(pdf.name, "| TITLE:", payload["title"], "| CATEGORY:", payload["category"])
        print("PARTIES:", [(p["name"], p["role"], p["page"]) for p in payload["parties"]])
        for k, v in payload["fields"].items():
            print("  FIELD", k, "=>", (v["value"][:80] if v["value"] else None), "| p", v["page"], "| q:", v["quote"][:60])
        print("OBLIGATIONS:")
        for o in payload["obligations"]:
            print("  -", o["title"], "| owner:", o["responsible_party"], "| ben:", o["beneficiary"],
                  "| due:", o["due_rule"], "| freq:", o["frequency"], "| date:", o["due_date"], "| p", o["page"])
        fields_v = {
            k: {"value": v["value"] if v["found"] else "Not specified", "quote": v["quote"], "page": v["page"], "section": v["section"], "found": v["found"]}
            for k, v in payload["fields"].items()
        }
        res = rules_engine.evaluate({"pages": pages, "sentences": iter_sentences(pages), "fields": fields_v, "obligations": payload["obligations"]}, today=date(2027, 1, 1))
        print("METRICS:", {k: v for k, v in res["metrics"].items() if k not in ("injection_flags",)})
        print("RISKS:")
        for r in res["risks"]:
            print("  -", r["rule_id"], r["severity"], "|", r["title"], "| p", r["page"], "| q:", (r["source_quote"] or "")[:60])


if __name__ == "__main__":
    main()
