import logging
import threading

from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import SessionLocal
from app.db.models import Document, DocumentChunk, DocumentExtraction
from app.services.chunker import chunk_pages
from app.services.embedding_service import EmbeddingError, embed_texts
from app.services.llm_service import (
    LLMAnalysisError,
    LLMField,
    LLMServiceError,
    analyze_document_text,
)
from app.services.ocr_service import (
    OcrError,
    TesseractNotAvailableError,
    check_tesseract,
    ocr_pdf_page,
    page_needs_ocr,
)
from app.services.pdf_extractor import PdfExtractionError, extract_pdf_text
from app.services.text_cleaner import clean_page_text

logger = logging.getLogger(__name__)

# Stored in documents.extracted_text between pages.
PAGE_SEPARATOR = "\f"

# Documents that a worker is processing in this backend process.
# This stops a second run for the same document (for example, a double
# "Re-run analysis" click) from changing the same rows at the same time.
_active_documents: set[str] = set()
_active_lock = threading.Lock()


def is_document_active(document_id: str) -> bool:
    with _active_lock:
        return document_id in _active_documents


def get_pending_documents() -> list[tuple[str, str]]:
    """Return documents that were interrupted before they finished."""
    db = SessionLocal()
    try:
        rows = db.execute(
            select(Document.id, Document.stored_path).where(
                Document.status.in_(["uploaded", "processing"]),
            )
        ).all()
        return [(row[0], row[1]) for row in rows]
    except SQLAlchemyError:
        logger.exception("Could not load pending documents.")
        return []
    finally:
        db.close()


def get_documents_missing_chunks() -> list[str]:
    """Return completed documents that have text but no search chunks yet."""
    db = SessionLocal()
    try:
        rows = db.scalars(
            select(Document.id).where(
                Document.status == "completed",
                Document.extracted_text.is_not(None),
                ~Document.chunks.any(),
            )
        ).all()
        return list(rows)
    except SQLAlchemyError:
        logger.exception("Could not load documents that need search indexing.")
        return []
    finally:
        db.close()


def _fail(db: Session, document: Document, message: str) -> None:
    document.status = "failed"
    document.error_message = message
    db.commit()


def _replace_extractions(
    db: Session, document_id: str, fields: list[LLMField]
) -> None:
    db.execute(
        delete(DocumentExtraction).where(
            DocumentExtraction.document_id == document_id
        )
    )

    for field in fields:
        name = field.field_name.strip()
        value = field.field_value.strip()
        if not name or not value:
            continue

        db.add(
            DocumentExtraction(
                document_id=document_id,
                field_name=name[:255],
                field_value=value,
                confidence=field.confidence,
                source_page=field.source_page,
            )
        )


def _replace_chunks(db: Session, document_id: str, pages: list[dict]) -> int:
    """Replace old chunks and store new chunks with embeddings.

    The caller commits. If embedding fails, the rollback keeps old chunks.
    """
    settings = get_settings()
    db.execute(
        delete(DocumentChunk).where(DocumentChunk.document_id == document_id)
    )

    chunks = chunk_pages(
        pages,
        chunk_size=settings.chunk_size,
        overlap=settings.chunk_overlap,
    )
    if not chunks:
        return 0

    vectors = embed_texts([chunk["content"] for chunk in chunks])
    if len(vectors) != len(chunks):
        raise EmbeddingError("The embedding model returned wrong vector count.")

    model_name = settings.embedding_model
    for chunk, vector in zip(chunks, vectors):
        db.add(
            DocumentChunk(
                document_id=document_id,
                chunk_index=chunk["chunk_index"],
                page_number=chunk["page_number"],
                content=chunk["content"],
                embedding=vector,
                embedding_model=model_name,
            )
        )
    return len(chunks)


def _pages_from_stored_text(extracted_text: str) -> list[dict]:
    return [
        {"page_number": index + 1, "text": text}
        for index, text in enumerate(extracted_text.split(PAGE_SEPARATOR))
    ]


def index_document(document_id: str) -> None:
    """Create chunks and embeddings for a completed document (backfill).

    Used for documents that finished before semantic search was added.
    """
    db = SessionLocal()
    try:
        document = db.get(Document, document_id)
        if document is None or document.status != "completed":
            return
        if document.extracted_text is None:
            return

        pages = _pages_from_stored_text(document.extracted_text)
        chunk_count = _replace_chunks(db, document_id, pages)
        db.commit()
        logger.info(
            "Indexed document %s for semantic search (%d chunk(s)).",
            document_id,
            chunk_count,
        )
    except EmbeddingError as exc:
        db.rollback()
        logger.warning("Could not index document %s: %s", document_id, exc)
    except Exception:
        db.rollback()
        logger.exception("Could not index document %s.", document_id)
    finally:
        db.close()


def process_document(document_id: str, stored_path: str) -> None:
    """Run the document pipeline and update the document status.

    Stages: extract PDF text -> OCR scanned pages -> clean text -> AI
    analysis -> chunk text -> embeddings.
    Status flow: uploaded -> processing -> completed
                                       -> failed
    """
    with _active_lock:
        if document_id in _active_documents:
            logger.info(
                "Document %s is already processing. Skipping duplicate run.",
                document_id,
            )
            return
        _active_documents.add(document_id)

    settings = get_settings()
    db = SessionLocal()
    try:
        document = db.get(Document, document_id)
        if document is None:
            return

        document.status = "processing"
        document.error_message = None
        db.commit()

        # Stage 1: extract selectable text from each page.
        try:
            raw_pages = extract_pdf_text(stored_path)
        except PdfExtractionError as exc:
            _fail(db, document, str(exc))
            return
        except Exception:
            logger.exception(
                "Unexpected text extraction error for document %s", document_id
            )
            _fail(db, document, "Could not extract text from this PDF.")
            return

        # Stage 2: clean page text.
        pages = [
            {
                "page_number": page["page_number"],
                "text": clean_page_text(page["text"]),
            }
            for page in raw_pages
        ]

        # Stage 3: OCR for pages that have little or no selectable text.
        ocr_pages: list[int] = []
        ocr_failures: list[dict] = []
        pages_needing_ocr = [
            page for page in pages if page_needs_ocr(page["text"])
        ]

        if pages_needing_ocr:
            try:
                check_tesseract()
            except TesseractNotAvailableError as exc:
                document.extracted_text = PAGE_SEPARATOR.join(
                    page["text"] for page in pages
                )
                document.ocr_pages = []
                document.ocr_failures = [
                    {
                        "page_number": page["page_number"],
                        "message": (
                            "OCR did not run because Tesseract is not available."
                        ),
                    }
                    for page in pages_needing_ocr
                ]
                db.commit()
                _fail(
                    db,
                    document,
                    "This PDF has scanned pages that need OCR, but "
                    f"{exc}",
                )
                return

            logger.info(
                "Running OCR for document %s on %d page(s).",
                document_id,
                len(pages_needing_ocr),
            )
            for page in pages_needing_ocr:
                page_number = page["page_number"]
                try:
                    ocr_text = clean_page_text(
                        ocr_pdf_page(stored_path, page_number)
                    )
                except TesseractNotAvailableError as exc:
                    ocr_failures.append(
                        {"page_number": page_number, "message": str(exc)}
                    )
                    continue
                except OcrError as exc:
                    logger.warning(
                        "OCR failed for document %s page %s: %s",
                        document_id,
                        page_number,
                        exc,
                    )
                    ocr_failures.append(
                        {"page_number": page_number, "message": str(exc)}
                    )
                    continue

                if ocr_text:
                    page["text"] = ocr_text
                    ocr_pages.append(page_number)
                else:
                    ocr_failures.append(
                        {
                            "page_number": page_number,
                            "message": "OCR found no text on this page.",
                        }
                    )

        document.extracted_text = PAGE_SEPARATOR.join(
            page["text"] for page in pages
        )
        document.ocr_pages = ocr_pages
        document.ocr_failures = ocr_failures
        db.commit()
        logger.info(
            "Text extraction finished for document %s (OCR pages: %s).",
            document_id,
            ocr_pages or "none",
        )

        if not any(page["text"].strip() for page in pages):
            document.summary = None
            document.document_type = None
            _replace_extractions(db, document_id, [])
            db.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.document_id == document_id
                )
            )
            db.commit()
            if pages_needing_ocr and ocr_failures:
                _fail(
                    db,
                    document,
                    "OCR could not extract text from this PDF. "
                    "Check that the scan is clear and in English.",
                )
            else:
                _fail(db, document, "No text could be extracted from this PDF.")
            return

        # Stage 4: AI analysis (summary, document type, structured fields).
        try:
            analysis = analyze_document_text(pages)
        except LLMServiceError as exc:
            logger.warning(
                "AI provider error for document %s: %s", document_id, exc
            )
            _fail(db, document, str(exc) or "AI analysis failed. Try again later.")
            return
        except LLMAnalysisError as exc:
            logger.warning(
                "AI analysis failed for document %s: %s", document_id, exc
            )
            _fail(
                db,
                document,
                "The AI model returned an invalid response. Try again later.",
            )
            return
        except Exception:
            logger.exception("AI analysis error for document %s", document_id)
            _fail(
                db,
                document,
                "AI analysis failed. Check the LLM settings or try again later.",
            )
            return

        document.summary = (analysis.summary or "").strip()[:5000] or None
        document.document_type = (
            (analysis.document_type or "unknown").strip()[:100] or "unknown"
        )
        _replace_extractions(db, document_id, analysis.fields)
        db.commit()
        logger.info("AI analysis finished for document %s.", document_id)

        # Stage 5: chunks and embeddings for semantic search.
        try:
            chunk_count = _replace_chunks(db, document_id, pages)
            db.commit()
        except EmbeddingError as exc:
            db.rollback()
            logger.warning(
                "Embedding failed for document %s: %s", document_id, exc
            )
            _fail(
                db,
                document,
                "This document could not be indexed for search. "
                f"{exc}",
            )
            return
        except Exception:
            db.rollback()
            logger.exception(
                "Unexpected embedding error for document %s", document_id
            )
            _fail(
                db,
                document,
                "Could not create search embeddings for this document. "
                "Try again later.",
            )
            return

        logger.info(
            "Stored %d search chunk(s) for document %s.",
            chunk_count,
            document_id,
        )

        document.status = "completed"
        document.error_message = None
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception(
            "Could not save processing result for document %s", document_id
        )
    except Exception:
        db.rollback()
        logger.exception(
            "Unexpected processing error for document %s", document_id
        )
        try:
            failed_document = db.get(Document, document_id)
            if failed_document is not None and failed_document.status != "completed":
                _fail(
                    db,
                    failed_document,
                    "Processing stopped because of an unexpected error. "
                    "Try again.",
                )
        except Exception:
            db.rollback()
            logger.exception(
                "Could not mark document %s as failed", document_id
            )
    finally:
        db.close()
        with _active_lock:
            _active_documents.discard(document_id)
