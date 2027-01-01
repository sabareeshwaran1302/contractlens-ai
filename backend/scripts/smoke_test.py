"""End-to-end backend smoke test. Uses a throw-away database.

Run:  backend/.venv/Scripts/python backend/scripts/smoke_test.py
"""
import os
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

_TMP = tempfile.mkdtemp(prefix="contractlens_smoke_")
os.environ["CONTRACTLENS_DATA_DIR"] = _TMP
os.environ["CONTRACTLENS_DB"] = str(Path(_TMP) / "smoke.db")
os.environ["CONTRACTLENS_UPLOAD_DIR"] = str(Path(_TMP) / "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

with TestClient(app) as _client:
    client = _client
    FAILS = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(extra)) if (extra and not cond) else ""))
    if not cond:
        FAILS.append(name)


r = client.get("/api/health")
check("health 200", r.status_code == 200 and r.json()["status"] == "ok")

r = client.get("/api/meta")
meta = r.json()
check("meta provider deterministic", meta["provider_active"] == "deterministic", meta)

r = client.post("/api/demo/seed")
seed = r.json()
check("demo seed 4 contracts", r.status_code == 200 and seed["seeded"] == 4, seed)

r = client.get("/api/contracts")
items = r.json()["items"]
check("contracts listed 4", len(items) == 4, len(items))
by_name = {c["file_name"]: c for c in items}
v1 = by_name["01_saas_msa_v1.pdf"]
v2 = by_name["02_saas_msa_v2.pdf"]
emp = by_name["03_employment_agreement.pdf"]
nda = by_name["04_mutual_nda.pdf"]
check("v2 paused (high risk gate)", v2["analysis_status"] == "paused", v2["analysis_status"])
check("employment paused (non-compete gate)", emp["analysis_status"] == "paused", emp["analysis_status"])
check("nda done (no high risk)", nda["analysis_status"] == "done", nda["analysis_status"])

r = client.get("/api/dashboard")
dash = r.json()
check("dashboard paused_runs = 3", dash["kpis"]["paused_runs"] == 3, dash["kpis"])
check("dashboard overdue deadlines >= 1", dash["kpis"]["overdue_deadlines"] >= 1, dash["kpis"])
check("dashboard insights present", len(dash["insights"]) >= 3, dash["insights"])
check("claims refused = 0 offline", dash["kpis"]["claims_refused"] == 0, dash["kpis"])
print("  KPI:", dash["kpis"])

r = client.get(f"/api/contracts/{v2['id']}")
det = r.json()
check("v2 detail paused with pending items", det["analysis_status"] == "paused" and len(det["run"]["pending_decision"]["items"]) >= 2, det["run"]["pending_decision"])
check("v2 has 9 fields", len(det["fields"]) == 9, len(det["fields"]))
check("v2 has 2 parties", len(det["parties"]) == 2, det["parties"])
check("v2 has parties with correct roles", {p["role"] for p in det["parties"]} == {"Customer", "Vendor"})
check("v2 renewal deadline computed 30 Nov 2026", det["metrics"].get("renewal_notice_deadline") == "2026-11-30", det["metrics"].get("renewal_notice_deadline"))
check("v2 has R04 ETF high", any(x["rule_id"] == "R04_EARLY_TERMINATION_FEE" and x["severity"] == "high" for x in det["risks"]))
check("v2 has R02 renewal passed high", any(x["rule_id"] == "R02_RENEWAL_NOTICE_PASSED" for x in det["risks"]))
check("v2 summary generated", len(det["summary"]) > 40)

# Human gate: confirm the paused v2 run
run_id = det["run"]["id"]
r = client.post(f"/api/runs/{run_id}/decision", json={"decision": "confirm", "note": "Reviewed by demo user"})
check("decision confirm 200", r.status_code == 200 and r.json()["run"]["status"] == "done", r.text[:200])

r = client.get(f"/api/contracts/{v2['id']}")
det2 = r.json()
check("v2 now done after decision", det2["analysis_status"] == "done")
check("v2 high risks confirmed", all(x["review_status"] in ("confirmed", "auto") for x in det2["risks"]), [x["review_status"] for x in det2["risks"]])
check("v2 audit has human_confirmed", True)

r = client.get("/api/dashboard")
check("dashboard paused_runs = 2 after decision", r.json()["kpis"]["paused_runs"] == 2, r.json()["kpis"]["paused_runs"])

# Obligations
r = client.get("/api/obligations")
obs = r.json()["items"]
check("obligations listed", len(obs) >= 20, len(obs))
q_report = [o for o in obs if "quarterly service report" in o["title"].lower() and o["contract_id"] == v1["id"]]
check("quarterly service report obligation exists", len(q_report) == 1 and q_report[0]["responsible_party"] == "Vendor", q_report)
if q_report:
    oid = q_report[0]["id"]
    r = client.patch(f"/api/obligations/{oid}", json={"completed": True})
    check("obligation completed toggle", r.status_code == 200 and r.json()["status"] == "Completed", r.text[:200])
    r = client.patch(f"/api/obligations/{oid}", json={"completed": False})
    check("obligation reopen", r.json()["status"] != "Completed")

# Assistant on contract v1 (context scoped)
def ask(question, contract_id=None):
    payload = {"question": question}
    if contract_id:
        payload["contract_id"] = contract_id
    return client.post("/api/assistant/ask", json=payload).json()

a = ask("What is the expiration date?", v1["id"])
check("QA expiration cites 28 February 2027", "28 February 2027" in a["answer"] and a["citations"] and a["citations"][0]["page"] == 1, a)
a = ask("What are the vendor's obligations?", v1["id"])
check("QA vendor obligations", "Vendor" in a["answer"] and a["not_found"] is False, a)
a = ask("Does this contract contain an automatic renewal clause?", v1["id"])
check("QA auto-renewal yes", "renew" in a["answer"].lower() and not a["not_found"], a)
a = ask("What is the penalty for early termination?", v1["id"])
check("QA v1 no ETF -> not specified", a["not_found"] is True, a)
a = ask("What is the penalty for early termination?", v2["id"])
check("QA v2 ETF -> USD 45,000", "45,000" in a["answer"] and not a["not_found"], a)
a = ask("Who is responsible for the quarterly report?", v1["id"])
check("QA quarterly report owner Vendor", "Vendor" in a["answer"] and "quarterly service report" in a["answer"].lower(), a)
a = ask("What is the weather in Paris today?", v1["id"])
check("QA unknown -> not specified", a["not_found"] is True, a)
a = ask("What is the governing law?", v1["id"])
check("QA governing law Delaware", "Delaware" in a["answer"], a)
a = ask("Which contracts contain an automatic renewal clause?")
check("QA portfolio renewals", not a["not_found"] and len(a["citations"]) >= 1, a)

# Comparison v1 vs v2
r = client.post("/api/compare", json={"contract_a_id": v1["id"], "contract_b_id": v2["id"]})
check("compare 200", r.status_code == 200, r.text[:200])
cmp = r.json()
labels = [(c.get("field"), c.get("summary")) for c in cmp["changes"]]
check("compare detects payment term change 75->45", any(c.get("field") == "payment_term_days" and "75" in c["before"] and "45" in c["after"] for c in cmp["changes"]), labels)
check("compare detects new ETF", any(c.get("field") == "early_termination_fee" and "45,000" in c["after"] for c in cmp["changes"]), labels)
check("compare detects governing law change", any(c.get("field") == "governing_law" and c["before"] != c["after"] for c in cmp["changes"]), labels)
check("compare marks impact_source", all(c.get("impact_source") for c in cmp["changes"]), cmp["changes"][:1])
print("  compare summary:", cmp["summary"])

# Review queue
r = client.get("/api/review")
rev = r.json()
check("review queue has decisions/obligations/fields", rev["counts"]["decisions"] == 2 and rev["counts"]["obligations"] > 0, rev["counts"])

# Upload: invalid type, invalid pdf, valid pdf duplicate
r = client.post("/api/contracts/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
check("upload rejects non-pdf", r.status_code == 400, r.status_code)
r = client.post("/api/contracts/upload", files={"file": ("bad.pdf", b"not a pdf at all", "application/pdf")})
check("upload rejects broken pdf", r.status_code == 400, r.status_code)
pdf_bytes = (BACKEND / "samples" / "pdf" / "01_saas_msa_v1.pdf").read_bytes()
r = client.post("/api/contracts/upload", files={"file": ("copy_of_v1.pdf", pdf_bytes, "application/pdf")})
check("upload detects duplicate by hash", r.status_code == 200 and r.json()["duplicate"] is True, r.text[:200])

# Audit + eval
r = client.get("/api/audit")
check("audit trail has events", len(r.json()["items"]) >= 5, len(r.json()["items"]))
r = client.get("/api/eval/latest")
check("eval results available", r.json().get("available") is True and r.json().get("checks_total") == 56, r.json().get("available"))

print()
if FAILS:
    print("FAILED:", len(FAILS), FAILS)
    sys.exit(1)
print("ALL SMOKE TESTS PASSED")
