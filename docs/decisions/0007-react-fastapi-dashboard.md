# 0007 — React + FastAPI dashboard instead of Streamlit

- **Date:** 2026-12-04
- **Status:** Accepted. Supersedes the Streamlit part of [0002](0002-python-uv-monorepo.md).
- **Deciders:** the team

## Context

Decision 0002 chose Streamlit for speed. The new plan needs login and roles, live updates, approval buttons for
key rotation, several pages (diagnosis, cleaning, energy, sites, security) and an assistant chat. That is an
application, not a data script, and the API must be testable and protected on its own.

## Decision

- **Backend:** FastAPI in `src/trusttwin/api/`, reading SQLite, with authentication and roles. Part of the Python
  package and tested with pytest.
- **Frontend:** React + Vite + TypeScript in `web/` in the same repository.
- Streamlit and the placeholder `src/trusttwin/dashboard/` are removed now; the first API and page come in P1.7.

## Consequences

- Two toolchains: uv for Python, Node for `web/`. P1.7 adds the Node setup, its lint/test commands and a CI job.
- The API is a contract (C12) used by the frontend and the assistant; it gets its own security tests (P2.7).
- Secrets (the Gemini key) stay on the server; the browser never receives them.
