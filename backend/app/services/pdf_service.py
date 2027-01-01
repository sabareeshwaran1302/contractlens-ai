"""PDF text extraction with page preservation (PyMuPDF)."""
import hashlib
from pathlib import Path

import fitz  # PyMuPDF


class PdfError(Exception):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_pages(pdf_bytes: bytes, max_pages: int = 60) -> list[str]:
    """Extract text from a PDF as a list of page strings (index 0 = page 1)."""
    if not pdf_bytes:
        raise PdfError("The file is empty.")
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise PdfError("This file is not a valid PDF.") from exc
    try:
        if doc.page_count == 0:
            raise PdfError("The PDF has no pages.")
        if doc.page_count > max_pages:
            raise PdfError(f"The PDF has {doc.page_count} pages. The limit is {max_pages} pages.")
        pages = []
        for page in doc:
            pages.append((page.get_text("text") or "").strip())
        return pages
    finally:
        doc.close()


def make_pdf(path: Path, pages_text: list[str]):
    """Create a simple text PDF (used to generate the synthetic sample contracts)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    for text in pages_text:
        page = doc.new_page(width=595, height=842)  # A4
        rect = fitz.Rect(56, 56, 595 - 56, 842 - 56)
        rc = page.insert_textbox(rect, text, fontsize=10.5, fontname="helv", lineheight=1.45, align=0)
        if rc < 0:
            raise PdfError(f"Text did not fit on one page for {path.name}. Shorten the page text.")
    doc.save(str(path))
    doc.close()
