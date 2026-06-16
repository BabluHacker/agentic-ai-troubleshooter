# Agentic AI Troubleshooter — One-Pager

An AI assistant that answers questions about our code and finds bugs — with links to the
exact lines — **without our source code ever leaving our boundary**. Only small, sanitized
snippets go to the AI (EU-region Claude), and every request is logged.

## What works today (PoC)

- **Ask** anything about the codebase → answers with file/line citations
- **Diagnose** bugs → the AI searches, greps, and reads files like an engineer, then explains
  the root cause and proposes a fix
- **Stays private** → source is indexed locally; only redacted snippets leave, all audited
- **Proven**: on a real repo it found two real security bugs (SQL injection, forged payment
  webhook) with fixes — in seconds

Runnable end-to-end: backend + web chat UI, 39 passing tests.

## The goal

**Make every engineer's questions about our code answerable in seconds, safely — so
onboarding and debugging stop eating senior engineers' time.**

We'll know it's ready for real use when:

- **Trusted** — login + permissions; people only see repos they're allowed to, every
  request audited. *(Security sign-off.)*
- **Accurate** — answers are correct and well-cited on real questions. *(≥80% rated
  helpful by a pilot team.)*
- **Current** — covers all our repos and updates automatically on every push.
- **In the workflow** — usable where engineers already work: web UI, plus an **MCP server**
  so any MCP-compatible client (Claude Desktop, Cursor, VS Code, Cline) and Slack can tap in.

## How we get there

| Phase | What it delivers |
|---|---|
| **Now** ✅ | Concept proven — secure, cited, agentic answers on one repo |
| **Pilot** (weeks) | Access control + auto-updating, multi-repo index → one team uses it daily |
| **Rollout** | Sharper search, **MCP server** + Slack, org-wide availability |

**Bottom line:** the hard part works. What's left is securing it and making it easy to reach.
