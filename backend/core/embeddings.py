from __future__ import annotations

from openai import OpenAI

from backend.core.settings import get_settings


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Return embedding vectors for each input string."""
    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY / JOB_BOT_OPENAI_API_KEY is not set")
    client = OpenAI(api_key=settings.openai_api_key)
    resp = client.embeddings.create(
        model=settings.openai_embedding_model,
        input=texts,
    )
    return [d.embedding for d in resp.data]
