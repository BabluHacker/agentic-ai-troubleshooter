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

## What's needed to put it in real use

1. **Access control** — SSO login + permissions so people only see repos they're allowed to
2. **Always current** — index all repos and auto-update on every push
3. **Better & everywhere** — sharper search, plus VS Code and Slack access

## Status

| Phase | Status |
|---|---|
| Prove the concept | ✅ Done |
| Secure pilot for one team | Next (weeks) |
| Org-wide rollout | After pilot |

**Bottom line:** the hard part works. What's left is securing it and making it easy to reach.
