import uuid
from pathlib import Path

from app.core.config import get_settings

PDF_SIGNATURE = b"%PDF-"


class FileValidationError(ValueError):
    """Raised when an uploaded file is not allowed."""


class FileTooLargeError(FileValidationError):
    """Raised when an uploaded file goes over the size limit."""


def validate_pdf(filename: str | None, data: bytes) -> None:
    settings = get_settings()

    if not filename:
        raise FileValidationError("A filename is required.")

    if Path(filename).suffix.lower() not in settings.allowed_extensions:
        raise FileValidationError("Only PDF files are allowed.")

    if not data:
        raise FileValidationError("The uploaded file is empty.")

    if len(data) > settings.max_upload_bytes:
        raise FileTooLargeError(
            f"The file is larger than the {settings.max_upload_mb} MB limit."
        )

    # Check the real content, not only the file extension.
    if not data.startswith(PDF_SIGNATURE):
        raise FileValidationError("The file content is not a valid PDF.")


def safe_display_name(filename: str | None) -> str:
    """Return a clean display name without path parts or control characters."""
    name = (filename or "").replace("\\", "/").split("/")[-1].strip()
    name = "".join(ch for ch in name if ch >= " " and ch != "\x7f")
    if not name:
        return "document.pdf"
    if len(name) > 255:
        suffix = Path(name).suffix[:20]
        name = name[: 255 - len(suffix)].rstrip() + suffix
    return name


def save_pdf(data: bytes) -> str:
    """Store the PDF under a generated name and return the stored path."""
    settings = get_settings()
    settings.upload_path.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}.pdf"
    stored_path = settings.upload_path / stored_name
    stored_path.write_bytes(data)

    return str(stored_path)
