from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.schemas import (
    SearchRequest,
    SearchResponse,
    SearchResultItem,
)
from app.services.retrieval_service import search_chunks

router = APIRouter(prefix="/search", tags=["search"])


@router.post("", response_model=SearchResponse)
def search_documents(
    request: SearchRequest,
    db: Session = Depends(get_db),
) -> SearchResponse:
    results, semantic_used = search_chunks(
        db,
        request.query,
        document_ids=request.document_ids,
        limit=request.limit,
    )

    return SearchResponse(
        query=request.query,
        results=[SearchResultItem(**item) for item in results],
        total=len(results),
        semantic_used=semantic_used,
    )
