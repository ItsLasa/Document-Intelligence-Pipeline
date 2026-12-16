from pathlib import Path

import pymupdf


class PdfExtractionError(Exception):
    """Raised when a PDF cannot be read or its text cannot be extracted."""


def extract_pdf_text(file_path: str) -> list[dict]:
    """Extract text from each PDF page, keeping page numbers.

    sort=True puts blocks in visual (top-to-bottom) order. This is much
    easier to read for forms, tables, and invoices.
    """
    path = Path(file_path)
    if not path.is_file():
        raise PdfExtractionError("The stored PDF file was not found.")

    try:
        with pymupdf.open(str(path)) as pdf:
            if pdf.needs_pass:
                raise PdfExtractionError("This PDF is password protected.")

            pages: list[dict] = []
            for page_index, page in enumerate(pdf):
                pages.append(
                    {
                        "page_number": page_index + 1,
                        "text": page.get_text("text", sort=True) or "",
                    }
                )
            return pages
    except PdfExtractionError:
        raise
    except Exception as exc:
        raise PdfExtractionError("Could not read this PDF file.") from exc
