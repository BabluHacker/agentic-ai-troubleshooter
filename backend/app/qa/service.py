"""QA service: embed → retrieve → build prompt → gateway → parse citations."""
from __future__ import annotations

import re

from app.config import get_settings
from app.egress.gateway import call as gateway_call
from app.qa.prompts import SYSTEM_PROMPT, build_context_block, build_user_message
from app.retrieval.embedder import embed_query
from app.retrieval.store import search

_CITATION_RE = re.compile(r"\[(\d+)\]")


def ask(question: str) -> dict:
    """
    Main QA entry point.

    Returns
    -------
    {
        "answer": str,
        "citations": [
            {
                "n": int,
                "path": str,
                "start_line": int,
                "end_line": int,
                "commit_sha": str,
                "url": str   # Bitbucket deep link to exact lines at pinned SHA
            },
            ...
        ]
    }
    """
    cfg = get_settings()

    # 1. Embed the question locally (no external call)
    query_vec = embed_query(question)

    # 2. Retrieve top-k chunks from Qdrant
    chunks = search(query_vec, cfg.top_k)

    if not chunks:
        return {
            "answer": "I could not find any relevant code in the indexed codebase.",
            "citations": [],
        }

    # 3. Build prompt
    context_block = build_context_block(chunks)
    user_msg = build_user_message(question, context_block)
    messages = [{"role": "user", "content": [{"text": user_msg}]}]

    # 4. Send through egress gateway (redact → audit → Bedrock)
    answer = gateway_call(messages=messages, system_prompt=SYSTEM_PROMPT)

    # 5. Parse [N] citation markers from the answer
    cited_indices: set[int] = {int(m) for m in _CITATION_RE.findall(answer)}

    # 6. Map to chunk metadata + build deep links (GitHub or Bitbucket)
    citations: list[dict] = []
    base = cfg.bitbucket_repo_url.rstrip("/").removesuffix(".git")
    is_github = "github.com" in base
    for idx in sorted(cited_indices):
        if 1 <= idx <= len(chunks):
            c = chunks[idx - 1]
            path = c.get("path", "")
            sha = c.get("commit_sha", "")
            start = c.get("start_line", 1)
            end = c.get("end_line", start)

            if is_github:
                url = f"{base}/blob/{sha}/{path}#L{start}-L{end}"
            else:
                url = f"{base}/src/{sha}/{path}#lines-{start}:{end}"

            citations.append(
                {
                    "n": idx,
                    "path": path,
                    "start_line": start,
                    "end_line": end,
                    "commit_sha": sha,
                    "url": url,
                }
            )

    return {"answer": answer, "citations": citations}
