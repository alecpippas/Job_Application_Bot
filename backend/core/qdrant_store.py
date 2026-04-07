from __future__ import annotations

import uuid

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from backend.core.settings import get_settings


def get_qdrant() -> QdrantClient:
    s = get_settings()
    if s.qdrant_api_key:
        return QdrantClient(url=s.qdrant_url, api_key=s.qdrant_api_key)
    return QdrantClient(url=s.qdrant_url)


def ensure_collections(vector_size: int) -> None:
    s = get_settings()
    client = get_qdrant()
    for name in (s.qdrant_collection_jobs, s.qdrant_collection_preferences):
        try:
            client.get_collection(name)
        except Exception:
            client.create_collection(
                collection_name=name,
                vectors_config=qm.VectorParams(size=vector_size, distance=qm.Distance.COSINE),
            )


def upsert_job_embedding(job_id: str, vector: list[float], payload: dict) -> None:
    """Upsert point; Qdrant point id is UUID derived from canonical job_id string."""
    s = get_settings()
    ensure_collections(len(vector))
    client = get_qdrant()
    point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, job_id))
    client.upsert(
        collection_name=s.qdrant_collection_jobs,
        points=[
            qm.PointStruct(
                id=point_id,
                vector=vector,
                payload=payload,
            )
        ],
    )


def upsert_preference_embedding(profile_id: str, vector: list[float], payload: dict) -> None:
    s = get_settings()
    ensure_collections(len(vector))
    client = get_qdrant()
    point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"pref:{profile_id}"))
    client.upsert(
        collection_name=s.qdrant_collection_preferences,
        points=[
            qm.PointStruct(
                id=point_id,
                vector=vector,
                payload=payload,
            )
        ],
    )
