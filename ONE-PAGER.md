# Agentic AI Troubleshooter — Project One-Pager

**What it is:** A self-hosted AI assistant that answers any developer question about our
codebase — and investigates and explains bugs — with citations to exact files and lines,
while **source code never leaves our boundary**. Only sanitized, query-scoped snippets cross
to an EU-region LLM (AWS Bedrock Claude), through a single auditable gateway.

---

## ✅ Accomplished so far (working PoC)

A complete, runnable end-to-end system, validated against a real private repository.

**Ingestion (in-boundary)**
- Clones a private repo (GitHub/Bitbucket), walks files, chunks them language-aware
- Two-stage secret stripping (detect-secrets at ingest + regex redaction at egress)
- Embeds locally (`BAAI/bge-base-en-v1.5`, no external API) and indexes in Qdrant

**Retrieval + answering**
- Semantic search returns the most relevant code; answers cite `file:lines` with clickable deep links
- Single auditable egress gateway: redact → cap tokens → **append-only audit log** → Bedrock

**Agentic troubleshooting (the differentiator)**
- The model investigates with tools — `search_code`, `grep`, `read_file`, `list_directory` —
  iterating like an engineer before answering
- **Diagnose mode** performs bug root-cause analysis: identifies the bug, explains why,
  proposes a fix diff, and rates severity
- Full investigation **trace** is surfaced in the UI for transparency

**Interfaces & quality**
- FastAPI backend (`/api/ask`, `/api/agent`) + React chat UI with Ask / Investigate / Diagnose modes
- 39 passing unit tests (redaction, chunking, citations); frontend type-checks clean

**Proven on a real repo:** the agent autonomously found two genuine vulnerabilities
(SQL injection in auth, missing Stripe webhook signature verification) with fixes — in seconds.

---

## 🔒 Security & compliance posture (by design)

- Full source stays in-boundary; only redacted, query-scoped fragments are sent out
- Every outbound call logged to an append-only audit trail (reviewable byte-for-byte)
- LLM backend is swappable — the gateway abstraction means we can change providers without
  touching ingestion, retrieval, or UI

---

## 🎯 Goal: get it ready to be used

The PoC proves the concept and the value. To move from "works on one machine" to
"trusted daily by the team," we need three things:

**1. Trust & access control** *(must-have for rollout)*
- SSO authentication + per-repo ACLs propagated into retrieval (users only see what they may)
- Egress kill switch + entropy-based secret scanning (beyond regex)
- Encryption at rest, DPIA, and a formal data-processing agreement

**2. Always-fresh, multi-repo knowledge**
- Index all relevant repos, not just one
- Webhook-driven incremental re-indexing on every push (no manual re-ingest)
- Pull in PRs, commit messages, and docs so answers link code to context

**3. Answer quality & reach**
- Hybrid search (semantic + exact-symbol) plus a reranker for sharper retrieval
- Code graph for "find all callers / trace this flow" multi-hop questions
- Deploy as proper services (separate embedding + vector + API tiers) and ship a
  VS Code extension and Slack bot where developers already work

---

## Recommended path

| Phase | Focus | Outcome |
|---|---|---|
| **Now** | ✅ PoC complete | Concept + value proven |
| **Next (weeks)** | SSO/ACLs, multi-repo, webhooks, hybrid search | A secure, always-current internal tool a pilot team can use daily |
| **Then** | Code graph, VS Code/Slack, observability | Org-wide rollout; "two minutes instead of forty" for everyday code questions |

**Bottom line:** the hard part — secure, cited, agentic retrieval over private code — works
today. The remaining work is hardening (access control, freshness) and reach (interfaces,
scale), not new invention.
