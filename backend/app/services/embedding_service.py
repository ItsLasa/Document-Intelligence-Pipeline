"""OpenRouter embeddings wrapper.

All provider calls stay in this module so the provider or model can be
changed later. Use the same model for documents and queries.
"""

from openai import APIConnectionError, APITimeoutError, OpenAI, RateLimitError

from app.core.config import get_settings

# Keep each request small so free models do not hit rate or size limits.
BATCH_SIZE = 16
MAX_INPUT_CHARS = 8000


class EmbeddingError(Exception):
    """Raised when the embedding provider fails or returns bad data."""


def _get_client() -> OpenAI:
    settings = get_settings()

    if not settings.llm_api_key:
        raise RuntimeError("LLM_API_KEY is not set in backend/.env")

    return OpenAI(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        timeout=45.0,
        max_retries=2,
    )


def embed_texts(
    texts: list[str], input_type: str = "passage"
) -> list[list[float]]:
    """Return one embedding vector for each input text.

    input_type is "passage" for document text and "query" for search queries.
    Some models (for example NVIDIA nemotron embeddings) require it.
    """
    settings = get_settings()

    if not settings.embedding_model:
        raise RuntimeError("EMBEDDING_MODEL is not set in backend/.env")

    if not texts:
        return []

    client = _get_client()
    vectors: list[list[float]] = []

    for start in range(0, len(texts), BATCH_SIZE):
        batch = [
            (text or " ").strip()[:MAX_INPUT_CHARS] or " "
            for text in texts[start : start + BATCH_SIZE]
        ]
        try:
            response = client.embeddings.create(
                model=settings.embedding_model,
                input=batch,
                extra_body={"input_type": input_type},
            )
        except RateLimitError as exc:
            raise EmbeddingError(
                "The embedding model rate limit was reached. Try again later."
            ) from exc
        except APITimeoutError as exc:
            raise EmbeddingError(
                "The embedding model did not answer in time. Try again."
            ) from exc
        except APIConnectionError as exc:
            raise EmbeddingError(
                "Could not connect to the embedding service. "
                "Check the internet connection."
            ) from exc
        except Exception as exc:
            # Check if it looks like an API key or model issue
            exc_str = str(exc).lower()
            if "api key" in exc_str or "invalid api key" in exc_str:
                raise EmbeddingError(
                    "The embedding API key is invalid or missing. "
                    "Check that NLLM_API_KEY in .env is set correctly."
                ) from exc
            if "model" in exc_str and "not found" in exc_str:
                raise EmbeddingError(
                    "The embedding model was not found. "
                    "Check that EMBEDDING_MODEL in .env matches a available model."
                ) from exc
            raise EmbeddingError(
                "Could not create embeddings with the configured model. "
                "Check the API key, model name, and internet connection."
            ) from exc

        ordered = sorted(response.data, key=lambda item: item.index)
        if len(ordered) != len(batch):
            raise EmbeddingError(
                "The embedding model returned an unexpected number of vectors."
            )

        for item in ordered:
            vector = list(item.embedding or [])
            if not vector:
                raise EmbeddingError(
                    "The embedding model returned an empty vector."
                )
            vectors.append(vector)

    return vectors
