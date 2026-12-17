"""Hybrid retrieval: semantic similarity plus keyword matching.

MySQL has no vector extension here. Embeddings are stored as JSON lists in
document_chunks, so cosine similarity is computed in Python. This is fast
enough for a local project with a small number of documents.
"""

import math
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Document, DocumentChunk
from app.services.embedding_service import EmbeddingError, embed_texts

# Ignore meaning-only matches below this cosine similarity. Without it,
# an unrelated query returns every chunk with a tiny score.
MIN_SEMANTIC_SIMILARITY = 0.15

_WORD_RE = re.compile(r"[a-z0-9]+")
_STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "was",
    "were",
    "what",
    "when",
    "where",
    "which",
    "who",
    "with",
}


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Return cosine similarity in [-1, 1], or 0 for invalid vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0

    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for x, y in zip(a, b):
        dot += x * y
        norm_a += x * x
        norm_b += y * y

    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


def _query_terms(query: str) -> list[str]:
    terms: list[str] = []
    for word in _WORD_RE.findall(query.lower()):
        if len(word) > 1 and word not in _STOP_WORDS and word not in terms:
            terms.append(word)
    return terms


def _keyword_score(content: str, query: str, terms: list[str]) -> float:
    if not terms:
        return 0.0
    lower = content.lower()
    matched = sum(1 for term in terms if term in lower)
    score = matched / len(terms)
    phrase = query.strip().lower()
    if len(phrase) >= 3 and phrase in lower:
        score = min(1.0, score + 0.25)
    return score


def search_chunks(
    db: Session,
    query: str,
    *,
    document_ids: list[str] | None = None,
    limit: int = 8,
) -> tuple[list[dict], bool]:
    """Find the most relevant chunks for a query.

    Returns (results, semantic_used). If the embedding provider fails, the
    search falls back to keyword matching so the app stays usable.
    """
    query = (query or "").strip()
    if not query:
        return [], False

    query_embedding: list[float] | None = None
    semantic_used = False
    try:
        vector = embed_texts([query], input_type="query")[0]
        if vector:
            query_embedding = vector
            semantic_used = True
    except (EmbeddingError, RuntimeError):
        query_embedding = None
        semantic_used = False

    statement = (
        select(DocumentChunk, Document)
        .join(Document, DocumentChunk.document_id == Document.id)
        .where(Document.status == "completed")
    )
    if document_ids:
        clean_ids = [document_id for document_id in document_ids if document_id]
        if clean_ids:
            statement = statement.where(Document.id.in_(clean_ids))

    rows = db.execute(statement).all()
    terms = _query_terms(query)
    scored: list[dict] = []

    for chunk, document in rows:
        content = chunk.content or ""
        keyword = _keyword_score(content, query, terms)

        similarity: float | None = None
        if query_embedding is not None and chunk.embedding:
            similarity = cosine_similarity(query_embedding, list(chunk.embedding))

        if similarity is not None:
            if keyword <= 0.0 and similarity < MIN_SEMANTIC_SIMILARITY:
                continue
            score = 0.7 * similarity + 0.3 * keyword
        else:
            if keyword <= 0.0:
                continue
            score = keyword

        scored.append(
            {
                "document_id": document.id,
                "filename": document.filename,
                "page_number": chunk.page_number,
                "chunk_index": chunk.chunk_index,
                "content": content,
                "similarity": (
                    round(similarity, 4) if similarity is not None else None
                ),
                "keyword_score": round(keyword, 4),
                "score": round(score, 4),
            }
        )

    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored[: max(1, limit)], semantic_used
