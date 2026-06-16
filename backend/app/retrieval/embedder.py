"""
Singleton sentence-transformers embedder.

Model: jinaai/jina-embeddings-v2-base-code
  - 768 dimensions, up to 8 192 token context
  - Code-retrieval-specialised; strong on mixed code+prose
  - Downloaded on first use (~640 MB) to ~/.cache/huggingface
  - Runs on MPS (Apple Silicon), CUDA, or CPU — auto-detected

The embedding model NEVER calls an external API; it runs fully in-process.
"""
from __future__ import annotations

from functools import lru_cache

from sentence_transformers import SentenceTransformer

from app.config import get_settings


@lru_cache(maxsize=1)
def _get_model() -> SentenceTransformer:
    cfg = get_settings()
    # trust_remote_code=True required for jina-embeddings-v2 custom pooling
    return SentenceTransformer(cfg.embedding_model, trust_remote_code=True)


def embed(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts. Returns L2-normalised float vectors."""
    model = _get_model()
    vectors = model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False,
        batch_size=32,
    )
    return vectors.tolist()


def embed_query(query: str) -> list[float]:
    """Embed a single query string (convenience wrapper)."""
    return embed([query])[0]
