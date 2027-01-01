"""Generate the synthetic sample contracts (PDF) and the evaluation answer key.

Run:  backend/.venv/Scripts/python backend/scripts/make_samples.py

All companies and people in these documents are fictional. The dates are set
around January 2027 so the demo shows live Overdue / Due soon / Upcoming states.
"""
import csv
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.services.pdf_service import make_pdf  # noqa: E402

PDF_DIR = BACKEND_DIR / "samples" / "pdf"
EVAL_DIR = BACKEND_DIR / "evaluation"

# ----------------------------------------------------------------------------
# 1. SaaS Master Services Agreement (Version A)
# ----------------------------------------------------------------------------
MSA_COMMON_P1_HEAD = """MASTER SERVICES AGREEMENT

This Master Services Agreement (the "Agreement") is entered into and effective as of 1 March 2026 (the "Effective Date") between Northwind Analytics Inc. ("Customer") and Cloudspire Systems LLC ("Vendor").

1. SERVICES
Vendor shall provide the cloud analytics platform and related support services described in Exhibit A.

2. TERM AND RENEWAL
This Agreement begins on the Effective Date and expires on 28 February 2027, unless earlier terminated.
After the initial term, this Agreement shall automatically renew for successive 12-month periods unless either party gives written notice of non-renewal at least 90 days before the end of the then-current term.

3. FEES AND PAYMENT
Customer shall pay an annual subscription fee of USD 120,000, invoiced annually in advance.
"""

MSA_V1_P1 = MSA_COMMON_P1_HEAD + """Payment terms are Net 75 days from the date of each invoice.
Vendor may increase the fees by 9% on each anniversary of the Effective Date.

4. TERMINATION
Either party may terminate this Agreement for convenience by providing 60 days written notice to the other party.
Either party may terminate immediately if the other party commits a material breach that remains uncured for 30 days after written notice.
"""

MSA_V2_P1 = MSA_COMMON_P1_HEAD + """Payment terms are Net 45 days from the date of each invoice.
Vendor may increase the fees by 9% on each anniversary of the Effective Date.

4. TERMINATION
Either party may terminate this Agreement for convenience by providing 60 days written notice to the other party.
If Customer terminates this Agreement for convenience before the expiration date, Customer shall pay Vendor an early termination fee of USD 45,000.
Either party may terminate immediately if the other party commits a material breach that remains uncured for 30 days after written notice.
"""

MSA_P2_COMMON = """5. SERVICE OBLIGATIONS
Vendor shall deliver a quarterly service report to Customer within 10 days after each calendar quarter ends.
Vendor shall maintain platform availability of at least 99.5% during each calendar month.
Customer shall provide accurate account data to Vendor within 5 business days after Vendor requests it.
Customer shall pay each invoice in accordance with Section 3.
The parties shall complete an annual security review by 31 January 2027.

6. CONFIDENTIALITY
Each party shall protect the other party's confidential information using reasonable care.

7. GOVERNING LAW
This Agreement is governed by the laws of {law}, without regard to its conflict of laws rules.

8. GENERAL
Neither party may assign this Agreement without the prior written consent of the other party.
"""

MSA_V1_P2 = MSA_P2_COMMON.format(law="the State of Delaware")
MSA_V2_P2 = MSA_P2_COMMON.format(law="the State of New York")

# ----------------------------------------------------------------------------
# 2. Employment Agreement
# ----------------------------------------------------------------------------
EMP_P1 = """EMPLOYMENT AGREEMENT

This Employment Agreement is entered into and effective as of 15 April 2026 (the "Effective Date") between Helixware Technologies Private Limited ("Employer") and Ananya Rao ("Employee").

1. POSITION AND DUTIES
Employee shall serve as a Junior Software Engineer and shall perform the duties assigned by Employer.

2. TERM
This Agreement continues until terminated in accordance with Section 4. It has no fixed expiration date.

3. COMPENSATION
Employer shall pay Employee a monthly salary of INR 180,000 on the 7th day of each calendar month.
Employer shall review the salary annually.

4. TERMINATION AND NOTICE
Either party may terminate this Agreement by giving 3 months written notice to the other party.
Employer may terminate immediately for cause.
"""

EMP_P2 = """5. RESTRICTIVE COVENANT
During the employment and for 12 months after termination, Employee shall not engage in or provide services to any competing business within India.

6. CONFIDENTIALITY
Employee shall keep all confidential information of Employer strictly confidential.

7. DECLARATIONS
Employee shall submit the annual conflict-of-interest declaration by 15 December 2026.

8. GOVERNING LAW
This Agreement is governed by the laws of India.
The courts at Bengaluru shall have exclusive jurisdiction.
"""

# ----------------------------------------------------------------------------
# 3. Mutual Non-Disclosure Agreement
# ----------------------------------------------------------------------------
NDA_P1 = """MUTUAL NON-DISCLOSURE AGREEMENT

This Mutual Non-Disclosure Agreement is entered into and effective as of 10 February 2026 (the "Effective Date") between Lumen Retail Pvt. Ltd. ("Party A") and Verity Labs LLP ("Party B").

1. PURPOSE
The parties wish to explore a potential commercial partnership and may share confidential information for that purpose.

2. CONFIDENTIALITY OBLIGATIONS
Each party shall protect the other party's confidential information using reasonable care.
Each party shall notify the other party within 5 business days after discovering any unauthorized disclosure of confidential information.

3. TERM
This Agreement begins on the Effective Date and expires on 10 February 2028.
Each party's confidentiality obligations survive for 3 years after expiry.
"""

NDA_P2 = """4. RETURN OF MATERIALS
Each party shall return or destroy all confidential materials within 30 days after receiving a written request from the other party.

5. EXCLUSIONS
Confidential information does not include information that is publicly available or independently developed.

6. GENERAL
Neither party shall disclose the terms of this Agreement to any third party without prior written consent.
"""

SAMPLES = [
    ("01_saas_msa_v1.pdf", [MSA_V1_P1, MSA_V1_P2]),
    ("02_saas_msa_v2.pdf", [MSA_V2_P1, MSA_V2_P2]),
    ("03_employment_agreement.pdf", [EMP_P1, EMP_P2]),
    ("04_mutual_nda.pdf", [NDA_P1, NDA_P2]),
]

# ----------------------------------------------------------------------------
# Answer key: contract, item_type, item_key, expected
#   field      -> item_key = field name, expected = text that must be in the value
#   party      -> item_key = role, expected = text that must be in the party name
#   obligation -> item_key = phrase in the obligation, expected = "owner=..|rule=.."
# ----------------------------------------------------------------------------
ANSWER_KEY = [
    # --- MSA v1 ---
    ("01_saas_msa_v1.pdf", "field", "effective_date", "1 March 2026"),
    ("01_saas_msa_v1.pdf", "field", "expiration_date", "28 February 2027"),
    ("01_saas_msa_v1.pdf", "field", "payment_terms", "Net 75"),
    ("01_saas_msa_v1.pdf", "field", "renewal_terms", "automatically renew"),
    ("01_saas_msa_v1.pdf", "field", "governing_law", "Delaware"),
    ("01_saas_msa_v1.pdf", "field", "contract_value", "USD 120,000"),
    ("01_saas_msa_v1.pdf", "field", "notice_period", "60 days"),
    ("01_saas_msa_v1.pdf", "field", "termination_conditions", "terminate this Agreement for convenience"),
    ("01_saas_msa_v1.pdf", "party", "Customer", "Northwind Analytics Inc."),
    ("01_saas_msa_v1.pdf", "party", "Vendor", "Cloudspire Systems LLC"),
    ("01_saas_msa_v1.pdf", "obligation", "quarterly service report", "owner=Vendor|rule=within 10 days"),
    ("01_saas_msa_v1.pdf", "obligation", "platform availability", "owner=Vendor|rule=99.5%"),
    ("01_saas_msa_v1.pdf", "obligation", "account data", "owner=Customer|rule=within 5 business days"),
    ("01_saas_msa_v1.pdf", "obligation", "annual security review", "owner=Each Party|rule=by 31 January 2027"),
    ("01_saas_msa_v1.pdf", "obligation", "protect the other party", "owner=Each Party|rule="),
    ("01_saas_msa_v1.pdf", "obligation", "annual subscription fee", "owner=Customer|rule="),
    # --- MSA v2 ---
    ("02_saas_msa_v2.pdf", "field", "effective_date", "1 March 2026"),
    ("02_saas_msa_v2.pdf", "field", "expiration_date", "28 February 2027"),
    ("02_saas_msa_v2.pdf", "field", "payment_terms", "Net 45"),
    ("02_saas_msa_v2.pdf", "field", "renewal_terms", "automatically renew"),
    ("02_saas_msa_v2.pdf", "field", "governing_law", "New York"),
    ("02_saas_msa_v2.pdf", "field", "contract_value", "USD 120,000"),
    ("02_saas_msa_v2.pdf", "field", "notice_period", "60 days"),
    ("02_saas_msa_v2.pdf", "field", "termination_conditions", "terminate this Agreement for convenience"),
    ("02_saas_msa_v2.pdf", "party", "Customer", "Northwind Analytics Inc."),
    ("02_saas_msa_v2.pdf", "party", "Vendor", "Cloudspire Systems LLC"),
    ("02_saas_msa_v2.pdf", "obligation", "quarterly service report", "owner=Vendor|rule=within 10 days"),
    ("02_saas_msa_v2.pdf", "obligation", "platform availability", "owner=Vendor|rule=99.5%"),
    ("02_saas_msa_v2.pdf", "obligation", "account data", "owner=Customer|rule=within 5 business days"),
    ("02_saas_msa_v2.pdf", "obligation", "annual security review", "owner=Each Party|rule=by 31 January 2027"),
    ("02_saas_msa_v2.pdf", "obligation", "protect the other party", "owner=Each Party|rule="),
    ("02_saas_msa_v2.pdf", "obligation", "annual subscription fee", "owner=Customer|rule="),
    ("02_saas_msa_v2.pdf", "obligation", "early termination fee", "owner=Customer|rule="),
    # --- Employment ---
    ("03_employment_agreement.pdf", "field", "effective_date", "15 April 2026"),
    ("03_employment_agreement.pdf", "field", "payment_terms", "7th day of each calendar month"),
    ("03_employment_agreement.pdf", "field", "governing_law", "India"),
    ("03_employment_agreement.pdf", "field", "contract_value", "INR 180,000"),
    ("03_employment_agreement.pdf", "field", "notice_period", "3 months"),
    ("03_employment_agreement.pdf", "field", "termination_conditions", "terminate this Agreement by giving 3 months"),
    ("03_employment_agreement.pdf", "party", "Employer", "Helixware Technologies Private Limited"),
    ("03_employment_agreement.pdf", "party", "Employee", "Ananya Rao"),
    ("03_employment_agreement.pdf", "obligation", "Junior Software Engineer", "owner=Employee|rule="),
    ("03_employment_agreement.pdf", "obligation", "monthly salary", "owner=Employer|rule=on the 7th day"),
    ("03_employment_agreement.pdf", "obligation", "review the salary", "owner=Employer|rule=annually"),
    ("03_employment_agreement.pdf", "obligation", "competing business", "owner=Employee|rule="),
    ("03_employment_agreement.pdf", "obligation", "confidential information", "owner=Employee|rule="),
    ("03_employment_agreement.pdf", "obligation", "conflict-of-interest", "owner=Employee|rule=by 15 December 2026"),
    # --- NDA ---
    ("04_mutual_nda.pdf", "field", "effective_date", "10 February 2026"),
    ("04_mutual_nda.pdf", "field", "expiration_date", "10 February 2028"),
    ("04_mutual_nda.pdf", "field", "confidentiality_term", "survive for 3 years"),
    ("04_mutual_nda.pdf", "party", "Party A", "Lumen Retail Pvt. Ltd."),
    ("04_mutual_nda.pdf", "party", "Party B", "Verity Labs LLP"),
    ("04_mutual_nda.pdf", "obligation", "protect the other party", "owner=Each Party|rule="),
    ("04_mutual_nda.pdf", "obligation", "notify the other party", "owner=Each Party|rule=within 5 business days"),
    ("04_mutual_nda.pdf", "obligation", "return or destroy", "owner=Each Party|rule=within 30 days"),
    ("04_mutual_nda.pdf", "obligation", "disclose the terms", "owner=Neither Party|rule="),
]


def main():
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    for name, pages in SAMPLES:
        path = PDF_DIR / name
        make_pdf(path, pages)
        print("wrote", path.relative_to(BACKEND_DIR), f"({len(pages)} pages)")
    key_path = EVAL_DIR / "answer_key.csv"
    with key_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["contract", "item_type", "item_key", "expected"])
        for row in ANSWER_KEY:
            w.writerow(row)
    print("wrote", key_path.relative_to(BACKEND_DIR), f"({len(ANSWER_KEY)} checks)")


if __name__ == "__main__":
    main()
