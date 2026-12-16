import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes import chat, documents, search
from app.core.config import get_settings
from app.db.database import init_db
from app.services.pipeline import (
    get_documents_missing_chunks,
    get_pending_documents,
    index_document,
    process_document,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_db()
        logger.info("Database is ready.")
        # Continue processing documents that are still waiting (for example,
        # after a backend restart or reload).
        pending = get_pending_documents()
        for document_id, stored_path in pending:
            asyncio.create_task(
                asyncio.to_thread(process_document, document_id, stored_path)
            )
        if pending:
            logger.info("Resumed %d pending document(s).", len(pending))

        # Index completed documents that were processed before semantic
        # search existed. Failures are logged and do not change status.
        missing_chunks = get_documents_missing_chunks()
        for document_id in missing_chunks:
            asyncio.create_task(
                asyncio.to_thread(index_document, document_id)
            )
        if missing_chunks:
            logger.info(
                "Indexing %d document(s) for semantic search.",
                len(missing_chunks),
            )
    except SQLAlchemyError:
        logger.warning(
            "Database is not available. Check DATABASE_URL and that "
            "MySQL is running in XAMPP.",
            exc_info=True,
        )
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router, prefix="/api/v1")
app.include_router(search.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(
    request: Request, exc: SQLAlchemyError
) -> JSONResponse:
    logger.error("Database error: %s", exc)
    return JSONResponse(
        status_code=503,
        content={
            "detail": (
                "Database is not available. Check that MySQL is running "
                "in XAMPP and that DATABASE_URL is correct."
            )
        },
    )


@app.get("/health")
@app.get("/api/v1/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
