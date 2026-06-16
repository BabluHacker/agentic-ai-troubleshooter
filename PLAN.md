# eClever AI Troubleshooter — Thin Proof-of-Concept

## Context

Per the PDF spec ("Agentic AI based troubleshooting & Code Knowledge Agent"), eClever wants a self-hosted RAG assistant over its Bitbucket codebase that answers developer questions with file/line citations — where the **full source never leaves the boundary**: only sanitized, query-scoped top-k chunks cross to an EU-region LLM through a single auditable egress gateway.

Agreed scope for this first build: **thin PoC** — one Bitbucket Cloud repo, semantic (vector) retrieval only, **AWS Bedrock Claude (eu-central-1) from day one**, Python (FastAPI) backend + minimal React chat UI. Skipped for now (post-PoC): code graph, BM25/hybrid, SSO/ACLs, Slack/VS Code, webhooks/incremental ingestion, Jira/Confluence.

Even in the PoC we keep the architectural seed of the real system: `egress/gateway.py` is the **only** module that calls out to Bedrock — it redacts, caps tokens, and writes an append-only audit JSONL of exactly what was sent.

## Project Layout (monorepo)

```
ai-troubleshooter/
├── .env.example
├── .gitignore                    # .env, data/, node_modules
├── backend/
│   ├── pyproject.toml            # Python 3.12
│   ├── app/
│   │   ├── config.py             # pydantic-settings from .env
│   │   ├── main.py               # FastAPI: POST /api/ask, GET /api/health
│   │   ├── ingest/
│   │   │   ├── repo.py           # git clone/pull via token URL; HEAD commit sha
│   │   │   ├── chunker.py        # language-aware chunking (swappable split_file fn)
│   │   │   ├── secrets_filter.py # detect-secrets + skip .env*/*.pem/etc.
│   │   │   └── pipeline.py       # CLI: python -m app.ingest.pipeline
│   │   ├── retrieval/
│   │   │   ├── embedder.py       # sentence-transformers singleton (MPS/CPU)
│   │   │   └── store.py          # Qdrant wrapper (embedded local mode)
│   │   ├── egress/
│   │   │   ├── gateway.py        # ONLY outbound module: redact → cap → audit → Bedrock Converse
│   │   │   ├── redactor.py       # regex redaction (AWS keys, JWTs, key=value secrets, emails, IPs, private-key blocks)
│   │   │   └── audit.py          # append-only JSONL: full redacted payload + response meta
│   │   └── qa/
│   │       ├── prompts.py        # system prompt + [1]..[k] chunk markers
│   │       └── service.py        # ask(): embed → top-k → gateway → map citations
│   └── tests/                    # test_chunker, test_redactor (most important), test_citations
├── frontend/                     # Vite + React + TS, no router/state lib
│   ├── vite.config.ts            # dev proxy /api → :8000
│   └── src/  App.tsx, api.ts, components/{ChatMessage,CitationList}.tsx
└── data/                         # gitignored: repo/, qdrant/, audit/*.jsonl
```

## Key Decisions

- **Source acquisition:** `git clone https://x-token-auth:{TOKEN}@bitbucket.org/{ws}/{repo}.git` (full tree + commit sha in one command). No REST API pagination for PoC. Re-ingest = pull + full re-index.
- **Chunking:** simple language-aware splitting — regex on top-level definition boundaries (`def |class `, `function |export `…), fallback fixed windows ~80 lines / 15 overlap, cap ~2,000 chars. Tree-sitter (`tree-sitter-language-pack`) is a stretch milestone behind a swappable `split_file()`.
- **File walk:** extension allowlist (.py .ts .tsx .js .java .kt .go .sql .md .yaml .yml .json .sh — tuned to repo); exclude node_modules/.git/dist/lockfiles/binaries/>1 MB.
- **Secret stripping at ingest:** detect-secrets scan → mask flagged lines; skip `.env*`, `*.pem`, `*.key`, `id_rsa*`, `credentials*` entirely. Second pass at egress (belt and braces, per spec).
- **Vector store:** Qdrant **embedded local mode** (`QdrantClient(path="data/qdrant")`) — no Docker. Collection `code_chunks`, 768-dim, cosine. Payload: repo, path, start/end line, commit_sha, language, text. Point ID = UUID5(repo:path:start_line:sha). Constraint: single-process — run ingest, then start the server.
- **Embedding model (in-boundary, local):** `jinaai/jina-embeddings-v2-base-code` via sentence-transformers (MPS) — code-retrieval-specialized, 768 dims, 8k context, ~640 MB. Configurable (`EMBEDDING_MODEL`/`EMBEDDING_DIM`); same model embeds chunks and queries. Never an external embedding API.
- **LLM:** Bedrock Converse API, region `eu-central-1`, model ID `eu.anthropic.claude-sonnet-4-5-20250929-v1:0` (EU cross-region inference profile — EU-only routing; bare model IDs won't work for new Claude models). Haiku profile as cheap dev knob.

## Query Flow

`POST /api/ask {question}` → embed query → Qdrant top-k (k=8) → prompt with chunks rendered as `[n] path (lines A-B, commit sha)` + system prompt ("answer ONLY from snippets, cite [n], say so if not present") → **egress gateway** (redact whole payload incl. question; truncate lowest-scored chunks to fit 16k-char budget; audit-log exact payload; Converse call) → parse `\[(\d+)\]` from answer → respond:

```json
{"answer": "...[3]...",
 "citations": [{"n":3, "path":"...", "start_line":120, "end_line":178,
   "url": "https://bitbucket.org/{ws}/{repo}/src/{sha}/{path}#lines-120:178"}]}
```

## Config (.env)

```
AWS_PROFILE / AWS_REGION=eu-central-1
BEDROCK_MODEL_ID=eu.anthropic.claude-sonnet-4-5-20250929-v1:0
BITBUCKET_REPO_URL / BITBUCKET_TOKEN (read scope)
EMBEDDING_MODEL=jinaai/jina-embeddings-v2-base-code  EMBEDDING_DIM=768
TOP_K=8  MAX_CONTEXT_CHARS=16000  DATA_DIR=./data
```

Run: `uv sync` → `python -m app.ingest.pipeline` → `uvicorn app.main:app --port 8000` → `npm run dev` (frontend, :5173).

## Build Order (each testable)

1. **Skeleton + Bedrock smoke test** — config, gateway with hardcoded "hello" Converse call. Proves AWS creds + model access first (highest-risk dependency). Audit JSONL from day one.
2. **Ingestion to JSON** — clone, walk, chunk, secret-strip; inspect chunks by eye on the real repo.
3. **Embed + index** — embedder + Qdrant; CLI query sanity check.
4. **/api/ask end-to-end** — retrieval → prompt → gateway → citations; test via curl; verify audit log.
5. **Redactor hardening + unit tests** — planted fake secrets in question and chunks.
6. **React UI** — chat page, markdown answer, [n] links, citation list → Bitbucket deep links.
7. **(Stretch)** tree-sitter chunker; BM25/hybrid.

## Verification

- Ingest real repo; record chunk/skip/secret-hit counts.
- 5–10 golden questions from someone who knows the repo; check answers + every citation link opens correct file/lines at pinned sha.
- **Boundary audit demo:** plant fake secret in a scratch file → ingest → ask a question that retrieves it → grep audit JSONL: secret appears only as `[REDACTED]`.
- Negative test: out-of-repo question → model declines.

## Prerequisites (user provides)

1. Bitbucket Cloud repo URL + repository access token (read) or app password.
2. AWS profile with **Bedrock model access granted for Claude in eu-central-1** (Bedrock console → Model access) + `bedrock:InvokeModel` on the `eu.` inference profile.
3. Python 3.12, Node 20+, ~2 GB disk (first run downloads ~640 MB embedding model).

## Top Risks

1. Bedrock access not enabled / wrong model-ID form (needs `eu.` profile ID) — mitigated by Milestone 1 smoke test.
2. Chunking quality on the repo's actual language mix — mitigated by Milestone 2 inspection + swappable splitter.
3. Regex redaction isn't bulletproof — acceptable for PoC because the audit JSONL makes every outbound byte reviewable; README must state production needs the full gateway (entropy scanning, kill switch).
