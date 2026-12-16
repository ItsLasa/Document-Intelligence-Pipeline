from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

DocumentStatus = Literal["uploaded", "processing", "completed", "failed"]


class OcrFailure(BaseModel):
    page_number: int
    message: str


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    file_size: int
    status: DocumentStatus
    created_at: datetime
    summary: str | None = None
    document_type: str | None = None
    error_message: str | None = None
    ocr_pages: list[int] | None = None
    ocr_failures: list[OcrFailure] | None = None

    @field_validator("created_at")
    @classmethod
    def assume_utc(cls, value: datetime) -> datetime:
        # MySQL DATETIME has no timezone. The app stores UTC, so add it back.
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class UploadDocumentResponse(BaseModel):
    id: str
    filename: str
    status: DocumentStatus


class DocumentListResponse(BaseModel):
    documents: list[DocumentResponse]
    total: int


class DocumentStatusResponse(BaseModel):
    id: str
    status: DocumentStatus
    error_message: str | None = None


class PageText(BaseModel):
    page_number: int
    text: str


class DocumentTextResponse(BaseModel):
    document_id: str
    filename: str
    pages: list[PageText]
    total_pages: int


class ExtractedField(BaseModel):
    field_name: str
    field_value: str
    confidence: float | None = None
    source_page: int | None = None


class DocumentExtractionsResponse(BaseModel):
    document_id: str
    fields: list[ExtractedField]


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    document_ids: list[str] | None = None
    limit: int = Field(default=8, ge=1, le=20)

    @field_validator("query")
    @classmethod
    def strip_query(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Query must not be empty.")
        return value


class SearchResultItem(BaseModel):
    document_id: str
    filename: str
    page_number: int | None = None
    chunk_index: int
    content: str
    similarity: float | None = None
    keyword_score: float
    score: float


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResultItem]
    total: int
    semantic_used: bool


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    document_ids: list[str] | None = None
    limit: int = Field(default=5, ge=1, le=8)

    @field_validator("question")
    @classmethod
    def strip_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Question must not be empty.")
        return value


class ChatSource(BaseModel):
    document_id: str
    filename: str
    page_number: int | None = None
    excerpt: str
    similarity: float | None = None


class ChatResponse(BaseModel):
    question: str
    answer: str
    sources: list[ChatSource]
