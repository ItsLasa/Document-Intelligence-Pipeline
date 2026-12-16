from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import get_db
from app.db.models import Document, DocumentExtraction
from app.db.schemas import (
    DocumentExtractionsResponse,
    DocumentListResponse,
    DocumentResponse,
    DocumentStatusResponse,
    DocumentTextResponse,
    ExtractedField,
    PageText,
    UploadDocumentResponse,
)
from app.services.file_storage import (
    FileTooLargeError,
    FileValidationError,
    safe_display_name,
    save_pdf,
    validate_pdf,
)
from app.services.pipeline import (
    PAGE_SEPARATOR,
    is_document_active,
    process_document,
)

router = APIRouter(prefix="/documents", tags=["documents"])


def _get_document_or_404(db: Session, document_id: str) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    return document


@router.post(
    "",
    response_model=UploadDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> UploadDocumentResponse:
    settings = get_settings()

    # Read one byte past the limit so oversized files can be rejected early.
    data = await file.read(settings.max_upload_bytes + 1)

    try:
        validate_pdf(file.filename, data)
    except FileTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except FileValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    stored_path = save_pdf(data)

    document = Document(
        filename=safe_display_name(file.filename),
        stored_path=stored_path,
        mime_type="application/pdf",
        file_size=len(data),
        status="uploaded",
    )

    db.add(document)
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        # Do not keep a file that has no database record.
        Path(stored_path).unlink(missing_ok=True)
        raise
    db.refresh(document)

    # Run processing after the response is sent. The frontend polls the
    # status endpoint until the document is completed or failed.
    background_tasks.add_task(
        process_document, document.id, document.stored_path
    )

    return UploadDocumentResponse(
        id=document.id,
        filename=document.filename,
        status=document.status,  # type: ignore[arg-type]
    )


@router.get("", response_model=DocumentListResponse)
def list_documents(db: Session = Depends(get_db)) -> DocumentListResponse:
    documents = db.scalars(
        select(Document).order_by(Document.created_at.desc())
    ).all()

    return DocumentListResponse(
        documents=[
            DocumentResponse.model_validate(document) for document in documents
        ],
        total=len(documents),
    )


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: str,
    db: Session = Depends(get_db),
) -> DocumentResponse:
    document = _get_document_or_404(db, document_id)
    return DocumentResponse.model_validate(document)


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
def get_document_status(
    document_id: str,
    db: Session = Depends(get_db),
) -> DocumentStatusResponse:
    document = _get_document_or_404(db, document_id)
    return DocumentStatusResponse(
        id=document.id,
        status=document.status,  # type: ignore[arg-type]
        error_message=document.error_message,
    )


@router.get("/{document_id}/text", response_model=DocumentTextResponse)
def get_document_text(
    document_id: str,
    db: Session = Depends(get_db),
) -> DocumentTextResponse:
    document = _get_document_or_404(db, document_id)

    if document.extracted_text is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Document text is not ready yet.",
        )

    raw_pages = document.extracted_text.split(PAGE_SEPARATOR)
    pages = [
        PageText(page_number=index + 1, text=text)
        for index, text in enumerate(raw_pages)
    ]

    return DocumentTextResponse(
        document_id=document.id,
        filename=document.filename,
        pages=pages,
        total_pages=len(pages),
    )


@router.get(
    "/{document_id}/extractions", response_model=DocumentExtractionsResponse
)
def get_document_extractions(
    document_id: str,
    db: Session = Depends(get_db),
) -> DocumentExtractionsResponse:
    document = _get_document_or_404(db, document_id)

    rows = db.scalars(
        select(DocumentExtraction)
        .where(DocumentExtraction.document_id == document.id)
        .order_by(
            DocumentExtraction.source_page,
            DocumentExtraction.field_name,
        )
    ).all()

    return DocumentExtractionsResponse(
        document_id=document.id,
        fields=[
            ExtractedField(
                field_name=row.field_name,
                field_value=row.field_value or "",
                confidence=row.confidence,
                source_page=row.source_page,
            )
            for row in rows
        ],
    )


@router.post(
    "/{document_id}/process",
    response_model=DocumentStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def reprocess_document(
    document_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> DocumentStatusResponse:
    document = _get_document_or_404(db, document_id)

    if document.status in ("uploaded", "processing") or is_document_active(
        document.id
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This document is already processing. Wait for it to finish.",
        )

    document.status = "processing"
    document.error_message = None
    db.commit()

    background_tasks.add_task(
        process_document, document.id, document.stored_path
    )

    return DocumentStatusResponse(
        id=document.id,
        status="processing",
        error_message=None,
    )
