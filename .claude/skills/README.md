# Shared agent skills

22 project skills, committed so every student and every AI tool gets the same versions. A skill is a
**workflow** that activates when a task matches its `description`; permanent rules live in
[`AGENTS.md`](../../AGENTS.md) and are never copied into a skill.

**`.claude/skills/` is the source.** It is mirrored to `.agents/skills/` (the folder Codex CLI and other tools
scan). After adding or changing a skill here:

```bash
uv run python scripts/sync_agent_skills.py           # regenerate the mirror
uv run python scripts/sync_agent_skills.py --check   # fail if the mirror is stale
```

Never edit `.agents/skills/` by hand. Where third-party skills came from: [`THIRD_PARTY_SKILLS.md`](THIRD_PARTY_SKILLS.md).

## Project skills (written for this repo)

| Skill | Use when |
|---|---|
| `dashboard` | "Open the dashboard": update from `dev`, run the editable board, share board changes as a PR |
| `inbox` | "Check my inbox", a pasted inbox message, "notify Tasbih about…", handing findings to their owners |
| `task-start` | Starting a task ("I'm starting P0.5"): board, input handoffs, contracts, plan, branch |
| `experiment-run` | Adding or running an experiment, producing a table or figure, checking a reported number |
| `task-handoff` | Finishing a task: handoff note, report section, `plan_board.py done`, one PR with all of it |
| `task-review` | "Review my task P1.5": the owner's review after merge (decision 0013); fixes own findings, hands others theirs, records it in the handoff |
| `gate-check` | "Are we ready for the gate?", "close the gate": items, owner reviews, then the gate record with approval per tick |
| `pr-ready` | Right before opening or updating a PR |
| `pr-review` | When someone asks for a review of a PR or branch (read-only; reviews are optional) |

## General engineering (third-party)

| Skill | Use when |
|---|---|
| `interview-me` | The ask is underspecified; extract the real goal before planning |
| `planning-and-task-breakdown` | Breaking a task into ordered, testable steps |
| `incremental-implementation` | Any change touching more than one file |
| `test-driven-development` | Implementing logic or fixing a bug |
| `debugging-and-error-recovery` | Tests fail or behaviour doesn't match expectations |
| `code-review-and-quality` | Default self-review before a PR |
| `code-simplification` | Working code that's harder to read than it should be |
| `security-and-hardening` | Signing, keys, TLS, ACLs, untrusted input, attacker code |
| `api-and-interface-design` | Designing a contract in `trusttwin.common` or a module boundary |
| `git-workflow-and-versioning` | Committing, branching, resolving conflicts |
| `documentation-and-adrs` | Recording a decision in `docs/decisions/`, updating architecture docs |
| `source-driven-development` | Library-specific code (pvlib, paho-mqtt, scikit-learn, XGBoost, MAPIE, SHAP, Flower, FastAPI, React) where docs matter |
| `doubt-driven-development` | A high-stakes or unfamiliar decision that deserves an adversarial second look |

Match the skill to the task; don't run every skill on every change.
