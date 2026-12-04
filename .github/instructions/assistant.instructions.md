---
applyTo: "src/trusttwin/api/assistant/**,src/trusttwin/api/assistant*.py"
---

# Assistant (Gemini): path-specific rules

Narrows `AGENTS.md` hard rules 2 and 9. Task P4.6; snapshot contract C13; evaluated in P5.6.

- **Read-only.** The assistant explains the system's state. It never calls an endpoint that changes state, triggers
  a response, approves a key rotation or makes a decision.
- **Numbers-only snapshot.** The model sees a structured snapshot (states, scores, residuals, causes, decisions with
  their reasons) built by code. No free text from devices, no keys, no certificates, no `.env` values.
- **Prompt injection.** Any text that reaches the model from data is quoted as data and the system prompt says so.
  Answers must cite snapshot values; a test plants an instruction in the data and checks the answer ignores it.
- **Offline first.** The default questions are answered from the snapshot without calling Gemini, so the demo works
  without a network or a key.
- **Key handling.** `GEMINI_API_KEY` is read from the environment on the server; never logged, never returned,
  never put in a prompt. Tests mock the Gemini client.
