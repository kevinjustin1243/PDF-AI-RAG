"""PDF text extraction using PyMuPDF (fitz).

Extraction is page-aware: each page's text is returned alongside its
1-based page number so chunkers can record provenance in metadata.
"""

from dataclasses import dataclass

import fitz  # PyMuPDF


@dataclass
class Page:
    number: int  # 1-based
    text: str


def extract_pages(pdf_bytes: bytes) -> list[Page]:
    """Extract text from an in-memory PDF, one entry per page.

    Pages with no extractable text are still included (empty string) so
    page numbering stays aligned with the source document.
    """
    pages: list[Page] = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for i, page in enumerate(doc):
            pages.append(Page(number=i + 1, text=page.get_text("text")))
    return pages


def page_count(pdf_bytes: bytes) -> int:
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        return doc.page_count
