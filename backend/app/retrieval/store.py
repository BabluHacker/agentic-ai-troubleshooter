"""
Qdrant vector store — embedded local mode (no Docker required).

Collection: code_chunks
  - 768-dim cosine vectors
  - Payload: repo, path, start_line, end_line, commit_sha, language, text
  - Point ID: UUID5(repo:path:start_line:sha)

Constraint: Qdrant embedded mode is single-process.
Run the ingest pipeline first, then start the FastAPI server.
"""
from __future__ import annotations

from functools import lru_cache

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from app.config import get_settings

COLLECTION = "code_chunks"


@lru_cache(maxsize=1)
def _get_client() -> QdrantClient:
    cfg = get_settings()
    cfg.qdrant_dir.mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=str(cfg.qdrant_dir))


def ensure_collection() -> None:
    client = _get_client()
    cfg = get_settings()
    existing = {c.name for c in client.get_collections().collections}
    if COLLECTION not in existing:
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=VectorParams(
                size=cfg.embedding_dim,
                distance=Distance.COSINE,
            ),
        )


def upsert_chunks(chunks: list[dict]) -> None:
    """
    Upsert a list of chunk dicts. Each dict must have:
      - 'point_id': str  (UUID5)
      - 'vector': list[float]
      - all payload fields (repo, path, start_line, end_line, commit_sha, language, text)
    """
    client = _get_client()
    ensure_collection()
    points = [
        PointStruct(
            id=c["point_id"],
            vector=c["vector"],
            payload={k: v for k, v in c.items() if k not in ("vector", "point_id")},
        )
        for c in chunks
    ]
    client.upsert(collection_name=COLLECTION, points=points, wait=True)


def search(query_vector: list[float], top_k: int) -> list[dict]:
    """
    Return the top-k most similar chunks as dicts.
    Each dict has 'score' plus all payload fields.
    """
    client = _get_client()
    ensure_collection()
    response = client.query_points(
        collection_name=COLLECTION,
        query=query_vector,
        limit=top_k,
        with_payload=True,
    )
    return [{"score": p.score, **(p.payload or {})} for p in response.points]
