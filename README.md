# Agentic AI Troubleshooter

A self-hosted RAG assistant over a private code repository. It answers developer
questions in natural language with citations back to exact files and lines —
while keeping source code inside your boundary. Only sanitized, query-scoped
chunks cross to an EU-region LLM (AWS Bedrock Claude), through a single auditable
egress gateway.

> Proof-of-concept. See [`PLAN.md`](./PLAN.md) for scope, design decisions, and roadmap.

## Architecture

```
question
  → embed locally (sentence-transformers)
  → retrieve top-k chunks (Qdrant, embedded)
  → build prompt with [N] numbered snippets
  → egress gateway: redact → cap → audit → Bedrock Converse
  → parse [N] citations → answer + repo deep links
```

- **Ingestion never leaves the box.** Repo is cloned locally, chunked, secret-scanned, embedded, and indexed in Qdrant.
- **`egress/gateway.py` is the only outbound module.** It redacts secrets, caps tokens, and writes an append-only audit JSONL of every payload sent.

## Modes

Three ways to query, exposed in the UI:

| Mode | Endpoint | What it does |
|---|---|---|
| **Ask** | `POST /api/ask` | Fast single-pass RAG: retrieve top-k → answer with citations. |
| **Investigate** | `POST /api/agent` `{mode:"investigate"}` | Agent explores the code with tools (search/grep/read/list) before answering. |
| **Diagnose** | `POST /api/agent` `{mode:"diagnose"}` | Bug root-cause analysis: locates the bug, explains it, proposes a fix diff, rates severity. |

### Agentic tool loop

In Investigate/Diagnose modes the model drives a multi-step Bedrock Converse
conversation, calling tools to gather evidence like an engineer would:

```
question → Bedrock(+tools) → [search_code · grep · read_file · list_directory] → … → cited answer
```

Every tool result is redacted and audited on its way back through the egress
gateway. The API returns the full tool-call **trace**, which the UI renders so
you can see exactly how the agent reasoned.

## Layout

```
backend/                FastAPI + ingestion + retrieval + egress
  app/
    config.py           settings from .env
    main.py             POST /api/ask, GET /api/health
    ingest/             clone, chunk, secret-filter, pipeline
    retrieval/          embedder + Qdrant store
    egress/             gateway, redactor, audit  (only Bedrock caller)
    qa/                 prompts + ask() service + agent loop + tools
  tests/                redactor, chunker, citation tests
frontend/               Vite + React + TS chat UI
```

## Quickstart

### 1. Configure

```bash
cd backend
cp .env.example .env
# fill in AWS keys, repo URL, and access token
```

| Var | Notes |
|---|---|
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | Bedrock access in `eu-central-1` |
| `BEDROCK_MODEL_ID` | EU inference profile, e.g. `eu.anthropic.claude-sonnet-4-5-...` |
| `BITBUCKET_REPO_URL` | HTTPS git URL (GitHub or Bitbucket) |
| `BITBUCKET_TOKEN` | read-scoped access token / PAT |
| `BITBUCKET_USERNAME` | only for Bitbucket Personal API tokens (blank for GitHub) |
| `EMBEDDING_MODEL` | default `BAAI/bge-base-en-v1.5` (768-dim, local) |

### 2. Backend

```bash
cd backend
uv sync

# verify Bedrock access
python -c "from app.egress.gateway import smoke_test; print(smoke_test())"

# index the repo
python -m app.ingest.pipeline

# run the API
uvicorn app.main:app --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173
```

## Tests

```bash
cd backend
pytest
```

## Security notes (PoC)

- Secrets are stripped twice: at ingest (`detect-secrets`) and at egress (regex redaction).
- Every outbound call is logged to `data/audit/audit.jsonl`.
- `.env` and `data/` are gitignored — never commit credentials or indexed content.
- Production would add: SSO + ACLs, entropy-based secret scanning, an egress kill switch, encryption at rest, and a DPIA. See `PLAN.md`.
