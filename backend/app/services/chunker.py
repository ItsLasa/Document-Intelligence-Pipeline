"""Split extracted text into page-aware chunks for embeddings and search."""

from app.core.config import get_settings

# Try to end a chunk at a natural text boundary.
_BREAK_MARKERS = ("\n\n", "\n", ". ", "! ", "? ", "; ", ", ", " ")
_MIN_BREAK_OFFSET = 80


def _find_break(text: str, start: int, end: int) -> int:
    window_start = max(start + _MIN_BREAK_OFFSET, end - 250)
    segment = text[window_start:end]
    for marker in _BREAK_MARKERS:
        index = segment.rfind(marker)
        if index != -1:
            return window_start + index + len(marker)
    return end


def chunk_page_text(text: str, *, chunk_size: int, overlap: int) -> list[str]:
    """Split one page of text into overlapping chunks."""
    text = (text or "").strip()
    if not text:
        return []

    if chunk_size <= 0 or overlap < 0:
        raise ValueError("Chunk size must be positive and overlap must be >= 0.")
    overlap = min(overlap, max(0, chunk_size // 2))

    chunks: list[str] = []
    start = 0
    length = len(text)

    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            end = _find_break(text, start, end)

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= length:
            break

        next_start = max(start + 1, end - overlap)
        # Do not start the overlap in the middle of a word.
        space = text.find(" ", next_start, end)
        if space != -1 and space - next_start < 40:
            next_start = space + 1
        start = next_start

    return chunks


def chunk_pages(
    pages: list[dict],
    *,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[dict]:
    """Return chunks with chunk order and source page number.

    Each page is chunked separately so every chunk keeps one page number.
    """
    settings = get_settings()
    size = settings.chunk_size if chunk_size is None else chunk_size
    chunk_overlap = settings.chunk_overlap if overlap is None else overlap

    result: list[dict] = []
    index = 0
    for page in pages:
        page_chunks = chunk_page_text(
            page.get("text") or "",
            chunk_size=size,
            overlap=chunk_overlap,
        )
        for content in page_chunks:
            result.append(
                {
                    "chunk_index": index,
                    "page_number": page.get("page_number"),
                    "content": content,
                }
            )
            index += 1
    return result
