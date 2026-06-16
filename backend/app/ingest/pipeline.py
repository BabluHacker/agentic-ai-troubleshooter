"""
Ingestion pipeline — CLI entry point.

Usage
-----
    cd backend
    python -m app.ingest.pipeline

Steps
-----
1. Clone / pull the configured Bitbucket repo (shallow, HEAD only).
2. Walk all files; apply extension allowlist and skip rules.
3. Chunk each file with language-aware splitting.
4. Mask secrets in chunk text with detect-secrets.
5. Embed chunks in batches of 64.
6. Upsert vectors + payload to Qdrant.

Re-running re-indexes the full repo (upsert is idempotent on point_id).
"""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

from app.config import get_settings
from app.ingest.chunker import ALLOWED_EXTENSIONS, EXTENSION_TO_LANGUAGE, split_file
from app.ingest.repo import clone_or_pull
from app.ingest.secrets_filter import mask_secrets, should_skip_file, should_skip_file_by_size
from app.retrieval.embedder import embed
from app.retrieval.store import upsert_chunks

_EMBED_BATCH = 64


def _point_id(repo: str, path: str, start_line: int, sha: str) -> str:
    """Stable UUID5 so re-indexing the same chunk is idempotent."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{repo}:{path}:{start_line}:{sha}"))


def run() -> None:
    cfg = get_settings()

    if not cfg.bitbucket_repo_url:
        print("ERROR: BITBUCKET_REPO_URL is not set in .env", file=sys.stderr)
        sys.exit(1)

    # ------------------------------------------------------------------
    # 1. Clone / pull
    # ------------------------------------------------------------------
    print(f"[ingest] repo   : {cfg.bitbucket_repo_url}")
    print(f"[ingest] dest   : {cfg.repo_dir}")
    commit_sha = clone_or_pull(
        cfg.bitbucket_repo_url,
        cfg.bitbucket_token,
        cfg.repo_dir,
        username=cfg.bitbucket_username,
    )
    print(f"[ingest] HEAD   : {commit_sha}")

    repo_slug = cfg.bitbucket_repo_url.rstrip("/").split("/")[-1].removesuffix(".git")

    # ------------------------------------------------------------------
    # 2 + 3 + 4. Walk → chunk → mask
    # ------------------------------------------------------------------
    all_chunks: list[dict] = []
    skipped_ext = skipped_rules = skipped_size = secret_hits = 0

    for fpath in cfg.repo_dir.rglob("*"):
        if not fpath.is_file():
            continue

        if fpath.suffix not in ALLOWED_EXTENSIONS:
            skipped_ext += 1
            continue

        rel = fpath.relative_to(cfg.repo_dir)

        if should_skip_file(rel):
            skipped_rules += 1
            continue

        if should_skip_file_by_size(fpath):
            skipped_size += 1
            continue

        language = EXTENSION_TO_LANGUAGE[fpath.suffix]
        raw_chunks = split_file(fpath, language)

        for chunk in raw_chunks:
            masked = mask_secrets(chunk.text)
            if masked != chunk.text:
                secret_hits += 1
            all_chunks.append(
                {
                    "repo": repo_slug,
                    "path": str(rel),
                    "start_line": chunk.start_line,
                    "end_line": chunk.end_line,
                    "commit_sha": commit_sha,
                    "language": language,
                    "text": masked,
                    "point_id": _point_id(repo_slug, str(rel), chunk.start_line, commit_sha),
                }
            )

    print(
        f"[ingest] chunks={len(all_chunks)}  "
        f"skipped_ext={skipped_ext}  skipped_rules={skipped_rules}  "
        f"skipped_size={skipped_size}  secret_hits={secret_hits}"
    )

    if not all_chunks:
        print("[ingest] Nothing to index. Check your repo URL and extension allowlist.")
        return

    # ------------------------------------------------------------------
    # 5 + 6. Embed in batches → upsert to Qdrant
    # ------------------------------------------------------------------
    total = len(all_chunks)
    for i in range(0, total, _EMBED_BATCH):
        batch = all_chunks[i : i + _EMBED_BATCH]
        vectors = embed([c["text"] for c in batch])
        for chunk, vec in zip(batch, vectors):
            chunk["vector"] = vec
        upsert_chunks(batch)
        done = min(i + _EMBED_BATCH, total)
        print(f"[ingest] indexed {done}/{total}", end="\r", flush=True)

    print(f"\n[ingest] Done — {total} chunks indexed.")


if __name__ == "__main__":
    run()
