# 0002 — One Python monorepo, managed with uv; Streamlit dashboard

- **Date:** 2026-11-30
- **Status:** Accepted
- **Deciders:** Ammar (repo owner)

## Context

The stack is Python-heavy (pvlib, scikit-learn, XGBoost, paho-mqtt). Seven laptops need identical environments,
and seats rotate every stage, so everyone must be able to run every component.

## Decision

- A single repository with one Python package, `trusttwin`, under `src/`.
- Python 3.12, managed by **uv**, with versions pinned in `uv.lock`.
- ruff for lint and format, pytest for tests, GitHub Actions CI on every PR.
- **Streamlit** for the dashboard (pure Python, fastest to build).
- ESP32 firmware (Stage 5) will live in a `firmware/` folder in the same repo.

## Consequences

- One `uv sync` sets up everything; one CI run checks everything.
- If the dashboard outgrows Streamlit, replacing it needs a new decision record.
