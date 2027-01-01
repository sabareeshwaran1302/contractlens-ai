"""Shared constants."""

NOT_SPECIFIED = "Not specified"

FIELD_ORDER = [
    "effective_date",
    "expiration_date",
    "renewal_terms",
    "payment_terms",
    "termination_conditions",
    "notice_period",
    "governing_law",
    "contract_value",
    "confidentiality_term",
]

FIELD_LABELS = {
    "effective_date": "Effective date",
    "expiration_date": "Expiration date",
    "renewal_terms": "Renewal terms",
    "payment_terms": "Payment terms",
    "termination_conditions": "Termination conditions",
    "notice_period": "Termination notice period",
    "governing_law": "Governing law",
    "contract_value": "Contract value",
    "confidentiality_term": "Confidentiality survival",
}

SEVERITY_WEIGHTS = {"high": 25, "medium": 12, "low": 5}

DUE_SOON_DAYS = 30

OBLIGATION_FREQUENCIES = ["One-time", "Monthly", "Quarterly", "Annual", "On request", "On notice", "Event-based", "Ongoing"]
