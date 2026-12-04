---
applyTo: "tests/**"
---

# Tests: path-specific rules

Narrows `AGENTS.md` "Code style" and "Honest verification".

## Deterministic, always

- Seed every RNG. Use the Clock interface or a fake clock; never sleep or read the wall clock.
- No network. Mock the broker and external APIs (Gemini, Open-Meteo, PVGIS) unless the test is explicitly an
  integration test, marked `@pytest.mark.integration` and skipped when the service is not available.
- No real keys: tests build throwaway keys in the test (`secrets.token_bytes(32)`), separate ones for main and
  reference.

## What to test

| Change | Expected |
|---|---|
| Docs, typo, comment | Nothing beyond the normal checks |
| New logic in a module | Unit tests for the logic, including the unhappy paths |
| Bug fix | A test that fails before the fix and passes after |
| Trust boundary (Verifier, signing, ACLs, KeyProvider) | Negative tests: forged, tampered, replayed, stale, wrong key, wrong topic; each rejected with the right cause |
| Contract in `trusttwin.common` | Known-answer tests that pin the format |
| Detector (twin, CUSUM, classifier) | A clean case that must **not** alarm and a fault case that must |
| API endpoint | Unauthenticated and wrong-role calls refused; no secret in any response |
| Assistant | Answers come from the snapshot; an injected instruction in the data does not change them |

## Guards worth keeping

- A test that no module under `src/trusttwin/gateway/` imports from or references `labels/` (grep the source).
- A test that main and reference devices are built with different key identities.

Never weaken an assertion, skip a test or add `# noqa` just to get green. If a test is wrong, fix it and say why
in the PR.
