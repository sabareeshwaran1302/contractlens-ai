# Sample contracts and expected results

This file explains the 4 sample contracts in `backend/data/samples/`.
Use them to test ContractLens. Each file is synthetic (fake company names).

## 1. MSA Version A (done)
- File: `msa_v1.pdf`
- What it is: A Master Services Agreement between Acme Corp and Beta LLC.
- What ContractLens extracts: parties, effective date, term, renewal, termination notice, payment terms, liability cap, confidentiality.
- Obligations found: pay invoices in 30 days, give 30 days termination notice, keep data confidential for 3 years.
- Review gate: none. Status = done (all claims verified).
- What you see: contract detail page with green "verified" badges. Obligations list shows 3 items.

## 2. MSA Version B (paused)
- File: `msa_v2.pdf`
- What it is: A newer version of the same MSA with changed terms.
- What ContractLens extracts: same fields as v1, but with different values (e.g., 60-day payment, 60-day notice).
- Obligations found: same 3 items with new values.
- Review gate: 2 claims are flagged "needs_review" because the quote text differs from the source. Status = paused.
- What you see: intervention card on the contract page. You must approve or reject each flagged item before it enters the register.

## 3. Employment Agreement (paused)
- File: `employment.pdf`
- What it is: An employment contract between a company and an employee.
- What ContractLens extracts: employee name, salary, start date, probation, notice period, non-compete.
- Obligations found: pay salary monthly, 30-day notice, non-compete for 12 months.
- Review gate: 1 claim flagged "needs_review". Status = paused.
- What you see: intervention card. Approve or reject to continue.

## 4. NDA (done)
- File: `nda.pdf`
- What it is: A Non-Disclosure Agreement between two companies.
- What ContractLens extracts: parties, effective date, term, confidentiality period, exceptions.
- Obligations found: keep information confidential for 5 years, return materials on request.
- Review gate: none. Status = done.
- What you see: contract detail with verified badges. Obligations list shows 2 items.

## How to test
1. Open the app.
2. Go to "Contracts" or "Upload".
3. Upload one of the sample PDFs.
4. Wait for analysis (a few seconds).
5. Open the contract detail page.
6. If status is "paused", go to "Review Queue" and approve or reject.
7. Go to "Obligations" to see tracked duties.
8. Go to "Timeline" to see deadlines.

## What "verified" means
- verified: the quote matches the contract text (similarity >= 0.96).
- needs_review: the quote is close but not exact (similarity 0.68 to 0.95). A human must check.
- refused: the quote does not match (similarity < 0.68). The item is not added.

## Evaluation
- Run `python evaluation/evaluate.py` from the `backend/` folder.
- Expected: 56/56 checks pass, fields F1 = 1.000, parties F1 = 1.000, obligations F1 = 0.902.
