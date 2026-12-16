"""OCR for scanned PDF pages using PyMuPDF rendering and Tesseract.

pytesseract is only a wrapper. The Tesseract executable must be installed
on the operating system, or TESSERACT_CMD must point to it.
"""

import io
import os
import shutil
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image

from app.core.config import get_settings


class TesseractNotAvailableError(Exception):
    """Tesseract is not installed or cannot be started."""


class OcrError(Exception):
    """OCR ran but failed for this page."""


def page_needs_ocr(text: str, min_chars: int | None = None) -> bool:
    """Return True when a page has little or no selectable text."""
    settings = get_settings()
    threshold = settings.ocr_min_chars if min_chars is None else min_chars
    return len((text or "").strip()) < threshold


def find_tesseract() -> str:
    """Return the path to the Tesseract executable."""
    settings = get_settings()
    configured = settings.tesseract_cmd.strip()

    if configured:
        if Path(configured).is_file() or shutil.which(configured):
            return configured
        raise TesseractNotAvailableError(
            "TESSERACT_CMD points to a file that was not found. "
            "Check the path in backend/.env."
        )

    on_path = shutil.which("tesseract")
    if on_path:
        return on_path

    candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidates.append(
            str(Path(local_app_data) / "Programs/Tesseract-OCR/tesseract.exe")
        )

    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate

    raise TesseractNotAvailableError(
        "Tesseract OCR is not installed or was not found. Install Tesseract, "
        "then set TESSERACT_CMD in backend/.env to tesseract.exe."
    )


def check_tesseract() -> str:
    """Check that Tesseract can start. Return its version text."""
    command = find_tesseract()
    try:
        pytesseract.pytesseract.tesseract_cmd = command
        version = pytesseract.get_tesseract_version()
    except Exception as exc:
        raise TesseractNotAvailableError(
            "Tesseract OCR was found but could not start. "
            "Check TESSERACT_CMD in backend/.env."
        ) from exc
    return str(version)


def ocr_pdf_page(file_path: str, page_number: int) -> str:
    """Render one PDF page to an image and read its text with Tesseract."""
    path = Path(file_path)
    if not path.is_file():
        raise OcrError("The stored PDF file was not found.")

    settings = get_settings()
    command = find_tesseract()

    try:
        with pymupdf.open(str(path)) as pdf:
            if page_number < 1 or page_number > pdf.page_count:
                raise OcrError("The page number is out of range for this PDF.")

            page = pdf[page_number - 1]
            pixmap = page.get_pixmap(
                dpi=settings.ocr_dpi,
                colorspace=pymupdf.csRGB,
                alpha=False,
            )
            image = Image.open(io.BytesIO(pixmap.tobytes("png")))
            image.load()
    except OcrError:
        raise
    except Exception as exc:
        raise OcrError(
            "Could not render this PDF page as an image for OCR."
        ) from exc

    try:
        pytesseract.pytesseract.tesseract_cmd = command
        text = pytesseract.image_to_string(image, lang=settings.ocr_language)
    except pytesseract.TesseractNotFoundError as exc:
        raise TesseractNotAvailableError(
            "Tesseract OCR could not start. Check TESSERACT_CMD in backend/.env."
        ) from exc
    except pytesseract.TesseractError as exc:
        raise OcrError(
            "OCR failed on this page. Check the Tesseract language data "
            f"({settings.ocr_language})."
        ) from exc
    except Exception as exc:
        raise OcrError("OCR failed on this page.") from exc

    return text or ""
