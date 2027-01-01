"""D5 - Evaluation harness for ContractLens.

Runs the full analysis pipeline fresh on the synthetic sample contracts in a
throw-away database, compares the result with the answer key
(evaluation/answer_key.csv) and runs a deterministic self-test of the evidence
verifier. Writes evaluation/results.json and prints a short report.

Run:  backend/.venv/Scripts/python backend/evaluation/evaluate.py
"""
import csv
import json
import os
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# Use a throw-away database so the demo database is never touched.
_TMP = tempfile.mkdtemp(prefix="contractlens_eval_")
os.environ["CONTRACTLENS_DATA_DIR"] = _TMP
os.environ["CONTRACTLENS_DB"] = str(Path(_TMP) / "eval.db")
os.environ["CONTRACTLENS_UPLOAD_DIR"] = str(Path(_TMP) / "uploads")

from app import config  # noqa: E402
from app.database import SessionLocal, init_db  # noqa: E402
from app.models import Contract, Obligation, Risk, VerifierLog  # noqa: E402
from app.services import pdf_service, pipeline, verifier  # noqa: E402
from app.services.chunking import iter_sentences  # noqa: E402

# Deterministic self-test of the evidence verifier (the 5 cases from the test matrix).
VERIFIER_CASES = [
    ("Correct quote", 1, "The contract expires on 28 February 2027.", "verified"),
    ("Light paraphrase", 1, "The contract ends on 28 February 2027.", "needs_review"),
    ("Fabricated quote", 1, "The vendor must pay a penalty of USD 99,000 to the customer.", "refused"),
    ("Quote claimed on the wrong page", 2, "The contract expires on 28 February 2027.", "needs_review"),
    ("Different whitespace and case", 1, "The   CONTRACT expires on 28 February 2027", "verified"),
]


def run_verifier_self_test():
    pages = [
        "1. TERM The contract expires on 28 February 2027. 2. FEES The annual fee is USD 120,000.",
        "3. LAW This Agreement is governed by the laws of the State of Delaware.",
    ]
    out = []
    for name, page, quote, expected in VERIFIER_CASES:
        res = verifier.verify_claim(quote, page, pages)
        out.append({
            "case": name, "expected": expected, "got": res["status"],
            "passed": res["status"] == expected, "note": res["note"],
        })
    return out


def prf(tp, predicted, expected):
    precision = tp / predicted if predicted else 0.0
    recall = tp / expected if expected else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {
        "precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3),
        "tp": tp, "predicted": predicted, "expected": expected,
    }


def run_eval():
    config.ensure_dirs()
    init_db()
    db = SessionLocal()
    key_path = config.EVAL_DIR / "answer_key.csv"
    rows = list(csv.DictReader(key_path.open(encoding="utf-8")))
    pdfs = sorted(config.SAMPLE_PDF_DIR.glob("*.pdf"))

    contracts = {}
    timings = {}
    providers = []
    for pdf in pdfs:
        data = pdf.read_bytes()
        pages = pdf_service.extract_pages(data)
        c = Contract(
            title=pdf.stem, family=pdf.stem, version_label="v1", file_name=pdf.name,
            file_hash=pdf_service.sha256_bytes(data), page_count=len(pages), pages=pages, is_demo=True,
        )
        db.add(c)
        db.commit()
        t0 = time.perf_counter()
        pipeline.run_analysis(db, c.id, mode="auto")
        timings[pdf.name] = time.perf_counter() - t0
        c = db.get(Contract, c.id)
        providers.append(c.provider or "")
        contracts[pdf.name] = c.id

    field_tp = field_pred = field_exp = 0
    party_tp = party_pred = party_exp = 0
    ob_tp = ob_pred = ob_exp = 0
    checks = []

    for name, cid in contracts.items():
        c = db.get(Contract, cid)
        predicted_fields = {
            f.field_name: f for f in c.fields
            if f.review_status not in ("not_specified", "refused") and f.value not in ("", "Not specified", None)
        }
        predicted_parties = {p.role: p for p in c.parties}
        predicted_obs = [o for o in c.obligations if o.review_status != "rejected"]
        field_pred += len(predicted_fields)
        party_pred += len(predicted_parties)
        ob_pred += len(predicted_obs)

        for row in [r for r in rows if r["contract"] == name and r["item_type"] == "field"]:
            field_exp += 1
            f = predicted_fields.get(row["item_key"])
            ok = bool(f and row["expected"].lower() in (f.value or "").lower())
            if ok:
                field_tp += 1
            checks.append({
                "contract": name, "type": "field", "key": row["item_key"], "expected": row["expected"],
                "actual": f.value if f else "(missing)", "passed": ok,
            })

        for row in [r for r in rows if r["contract"] == name and r["item_type"] == "party"]:
            party_exp += 1
            p = predicted_parties.get(row["item_key"])
            ok = bool(p and row["expected"].lower() in (p.name or "").lower())
            if ok:
                party_tp += 1
            checks.append({
                "contract": name, "type": "party", "key": row["item_key"], "expected": row["expected"],
                "actual": p.name if p else "(missing)", "passed": ok,
            })

        for row in [r for r in rows if r["contract"] == name and r["item_type"] == "obligation"]:
            ob_exp += 1
            key = row["item_key"].lower()
            found = [o for o in predicted_obs if key in ((o.title or "") + " " + (o.description or "")).lower()]
            exp_owner = exp_rule = ""
            for part in row["expected"].split("|"):
                if part.lower().startswith("owner="):
                    exp_owner = part[6:]
                elif part.lower().startswith("rule="):
                    exp_rule = part[5:]
            ok = bool(found)
            if ok and exp_owner:
                ok = any(exp_owner.lower() in (o.responsible_party or "").lower() for o in found)
            if ok and exp_rule:
                ok = any(
                    exp_rule.lower() in ((o.due_rule or "") + " " + (o.due_date or "") + " " + (o.description or "")).lower()
                    for o in found
                )
            if ok:
                ob_tp += 1
            checks.append({
                "contract": name, "type": "obligation", "key": row["item_key"], "expected": row["expected"],
                "actual": "; ".join(f"{o.title} [{o.responsible_party}] ({o.due_rule})" for o in found[:2]) or "(missing)",
                "passed": ok,
            })

    # Claim verification stats from the verifier log
    logs = db.query(VerifierLog).all()
    claims_verified = len([v for v in logs if v.status == "verified"])
    claims_needs_review = len([v for v in logs if v.status == "needs_review"])
    claims_refused = len([v for v in logs if v.status == "refused"])
    claims_total = claims_verified + claims_needs_review + claims_refused

    self_test = run_verifier_self_test()
    checks_passed = len([c for c in checks if c["passed"]])
    checks_total = len(checks)

    per_contract = []
    for name, cid in contracts.items():
        c = db.get(Contract, cid)
        cc = [x for x in checks if x["contract"] == name]
        per_contract.append({
            "contract": name, "title": c.title, "provider": c.provider,
            "checks_passed": len([x for x in cc if x["passed"]]), "checks_total": len(cc),
            "seconds": round(timings.get(name, 0.0), 3),
            "obligations": len([o for o in c.obligations if o.review_status != "rejected"]),
            "risk_flags": len(c.risks),
            "risk_score": c.risk_score,
        })

    results = {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "documents": len(pdfs),
        "providers_used": sorted(set(p for p in providers if p)),
        "checks_total": checks_total,
        "checks_passed": checks_passed,
        "check_accuracy": round(checks_passed / checks_total, 3) if checks_total else 0.0,
        "fields": prf(field_tp, field_pred, field_exp),
        "parties": prf(party_tp, party_pred, party_exp),
        "obligations": prf(ob_tp, ob_pred, ob_exp),
        "claims_total": claims_total,
        "claims_verified": claims_verified,
        "claims_needs_review": claims_needs_review,
        "claims_refused": claims_refused,
        "verified_rate": round(claims_verified / claims_total, 3) if claims_total else 0.0,
        "seconds_per_document": round(sum(timings.values()) / max(len(timings), 1), 3),
        "total_seconds": round(sum(timings.values()), 3),
        "verifier_self_test": {
            "passed": len([c for c in self_test if c["passed"]]),
            "total": len(self_test),
            "cases": self_test,
        },
        "per_contract": per_contract,
        "failed_checks": [c for c in checks if not c["passed"]],
        "limitations": [
            "The answer key covers 4 synthetic contracts written for this demo. It does not prove accuracy on real contracts.",
            "In offline mode the deterministic extractor is evaluated. With an API key, the LLM extractor runs instead and numbers will differ.",
            "The verifier checks quotes against extracted PDF text; scanned PDFs without a text layer are out of scope.",
        ],
    }
    config.EVAL_RESULTS.write_text(json.dumps(results, indent=2), encoding="utf-8")
    db.close()
    return results


def print_summary(r):
    print("=" * 68)
    print("ContractLens evaluation")
    print("=" * 68)
    print(f"Documents: {r['documents']}   Providers: {', '.join(r['providers_used']) or 'none'}")
    print(f"Answer-key checks: {r['checks_passed']} / {r['checks_total']} passed ({r['check_accuracy'] * 100:.1f}%)")
    for name in ("fields", "parties", "obligations"):
        m = r[name]
        print(f"  {name:12s} precision {m['precision']:.3f}  recall {m['recall']:.3f}  F1 {m['f1']:.3f}  (tp={m['tp']} pred={m['predicted']} exp={m['expected']})")
    print(f"Claims verified: {r['claims_verified']} / {r['claims_total']} ({r['verified_rate'] * 100:.1f}%)  needs review: {r['claims_needs_review']}  refused: {r['claims_refused']}")
    t = r["verifier_self_test"]
    print(f"Verifier self-test: {t['passed']} / {t['total']} cases passed")
    for c in t["cases"]:
        mark = "PASS" if c["passed"] else "FAIL"
        print(f"  [{mark}] {c['case']}: expected {c['expected']}, got {c['got']}")
    print(f"Average time per document: {r['seconds_per_document']:.3f} s")
    if r["failed_checks"]:
        print("Failed checks:")
        for c in r["failed_checks"]:
            print(f"  - {c['contract']} [{c['type']}] {c['key']}: expected '{c['expected']}', got '{c['actual']}'")
    print("Results written to evaluation/results.json")


if __name__ == "__main__":
    result = run_eval()
    print_summary(result)
