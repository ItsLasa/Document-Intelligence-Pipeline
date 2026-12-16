import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.schemas import ChatRequest, ChatResponse, ChatSource
from app.services.llm_service import (
    NO_ANSWER,
    ChatError,
    LLMServiceError,
    answer_question,
)
from app.services.retrieval_service import search_chunks

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])

_NOT_FOUND_PHRASES = (
    "could not find",
    "couldn't find",
    "cannot find",
    "can't find",
    "not find",
    "not mentioned",
    "no information",
    "does not contain",
    "do not contain",
    "not provided",
    "not found",
    "unable to find",
    "no relevant information",
    "does not mention",
    "do not mention",
)


def _looks_like_not_found(answer: str) -> bool:
    lower = answer.lower()
    return any(phrase in lower for phrase in _NOT_FOUND_PHRASES)


def _make_excerpt(content: str, max_chars: int = 400) -> str:
    compact = " ".join((content or "").split())
    if len(compact) <= max_chars:
        return compact
    return compact[:max_chars].rstrip() + "..."


@router.post("", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    db: Session = Depends(get_db),
) -> ChatResponse:
    chunks, _semantic_used = search_chunks(
        db,
        request.question,
        document_ids=request.document_ids,
        limit=request.limit,
    )

    if not chunks:
        return ChatResponse(
            question=request.question,
            answer=NO_ANSWER,
            sources=[],
        )

    try:
        result = answer_question(request.question, chunks)
    except LLMServiceError as exc:
        logger.warning("Chat provider error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except ChatError as exc:
        logger.warning("Chat answer parse failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI model returned an invalid answer. Try again.",
        ) from exc
    except Exception:
        logger.exception("Chat generation failed.")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "The AI model could not answer right now. "
                "Check the LLM settings or try again later."
            ),
        )

    answer_text = result.answer.strip() or NO_ANSWER
    not_found = _looks_like_not_found(answer_text)
    used_sources: list[int] = [] if not_found else result.used_sources

    if not used_sources and not not_found:
        # The model gave an answer but no source numbers. Show the top
        # retrieved passages so the user can still verify the answer.
        used_sources = list(range(1, min(len(chunks), 3) + 1))

    sources: list[ChatSource] = []
    for number in used_sources:
        chunk = chunks[number - 1]
        sources.append(
            ChatSource(
                document_id=chunk["document_id"],
                filename=chunk["filename"],
                page_number=chunk["page_number"],
                excerpt=_make_excerpt(chunk["content"]),
                similarity=chunk["similarity"],
            )
        )

    return ChatResponse(
        question=request.question,
        answer=answer_text,
        sources=sources,
    )
