---
applyTo: "src/trusttwin/api/**,web/**"
---

# API and web dashboard: path-specific rules

Narrows `AGENTS.md` hard rules 2 and 9. The API is contract C12 (owner tasks P0.7 → P1.7 → P2.7); decision 0007.

## API (FastAPI, `src/trusttwin/api/`)

- Every endpoint that changes state (approvals, settings, response actions) requires login and the right role.
  Read endpoints require login too once P2.7 lands auth.
- Key-rotation approval is a separate, logged human action; no endpoint rotates a key without it.
- Responses never contain key material, certificates, the Gemini key or raw signed payloads.
- The API reads the store (C4) and the gateway's outputs; it never reads `labels/`.
- Validate every input with Pydantic models; return clear 4xx errors, never a stack trace.
- Tests use FastAPI's test client with an in-memory or temporary SQLite database.

## Web (`web/`, React + Vite + TypeScript)

- The browser never receives secrets. Config that must stay private lives in the server's `.env`.
- Data comes from the API only; no direct database or broker access from the frontend.
- Text from devices or the assistant is rendered as text, never as HTML.
- Node tooling, lint and tests are set up by P1.7; until then nothing in `web/` is required by CI.
