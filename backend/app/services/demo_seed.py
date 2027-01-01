"""Demo mode: seed the synthetic sample contracts and run the analysis pipeline on them."""
from .. import config
from ..models import Contract
from . import pipeline
from .pdf_service import extract_pages, sha256_bytes

DEMO_SPECS = [
    {"file": "01_saas_msa_v1.pdf", "title": "SaaS Master Services Agreement", "family": "SaaS Master Services Agreement", "version_label": "Version A"},
    {"file": "02_saas_msa_v2.pdf", "title": "SaaS Master Services Agreement", "family": "SaaS Master Services Agreement", "version_label": "Version B"},
    {"file": "03_employment_agreement.pdf", "title": "Employment Agreement", "family": "Employment Agreement", "version_label": "v1"},
    {"file": "04_mutual_nda.pdf", "title": "Mutual Non-Disclosure Agreement", "family": "Mutual NDA", "version_label": "v1"},
]


def seed_demo(db, mode="auto", today=None):
    """Create the demo contracts once (deduplicated by file hash). Returns their ids."""
    ids = []
    for spec in DEMO_SPECS:
        path = config.SAMPLE_PDF_DIR / spec["file"]
        if not path.exists():
            continue
        data = path.read_bytes()
        fhash = sha256_bytes(data)
        existing = db.query(Contract).filter(Contract.file_hash == fhash).first()
        if existing:
            ids.append(existing.id)
            continue
        pages = extract_pages(data)
        c = Contract(
            title=spec["title"], family=spec["family"], version_label=spec["version_label"],
            file_name=spec["file"], file_hash=fhash, page_count=len(pages), pages=pages,
            is_demo=True,
        )
        db.add(c)
        db.commit()
        pipeline.run_analysis(db, c.id, mode=mode, today=today)
        ids.append(c.id)
    return ids
