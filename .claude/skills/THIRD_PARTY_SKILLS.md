# Third-party skills

Skills that came from outside this repo, pinned to the upstream commit they were copied from. Updates are never
pulled automatically: a new upstream version is a normal PR, so every student stays on the same behaviour.

| Skill | Source | Upstream path | Commit | License |
|---|---|---|---|---|
| `planning-and-task-breakdown` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | `skills/planning-and-task-breakdown/SKILL.md` | `7cb7a20b` | MIT |
| `incremental-implementation` | addyosmani/agent-skills | `skills/incremental-implementation/SKILL.md` | `7cb7a20b` | MIT |
| `test-driven-development` | addyosmani/agent-skills | `skills/test-driven-development/SKILL.md` | `7cb7a20b` | MIT |
| `debugging-and-error-recovery` | addyosmani/agent-skills | `skills/debugging-and-error-recovery/SKILL.md` | `7cb7a20b` | MIT |
| `code-review-and-quality` † | addyosmani/agent-skills | `skills/code-review-and-quality/SKILL.md` | `7cb7a20b` | MIT |
| `code-simplification` | addyosmani/agent-skills | `skills/code-simplification/SKILL.md` | `7cb7a20b` | MIT |
| `security-and-hardening` | addyosmani/agent-skills | `skills/security-and-hardening/SKILL.md` | `7cb7a20b` | MIT |
| `api-and-interface-design` | addyosmani/agent-skills | `skills/api-and-interface-design/SKILL.md` | `7cb7a20b` | MIT |
| `git-workflow-and-versioning` § | addyosmani/agent-skills | `skills/git-workflow-and-versioning/SKILL.md` | `7cb7a20b` | MIT |
| `documentation-and-adrs` | addyosmani/agent-skills | `skills/documentation-and-adrs/SKILL.md` | `7cb7a20b` | MIT |
| `source-driven-development` | addyosmani/agent-skills | `skills/source-driven-development/SKILL.md` | `7cb7a20b` | MIT |
| `interview-me` | addyosmani/agent-skills | `skills/interview-me/SKILL.md` | `7cb7a20b` | MIT |
| `doubt-driven-development` | addyosmani/agent-skills | `skills/doubt-driven-development/SKILL.md` | `7cb7a20b` | MIT |

Bodies are as upstream, except:

- **† `code-review-and-quality`:** frontmatter `description` narrowed to "the default self-review before a PR" and
  pointed at this repo's `pr-review` for reviewing someone else's PR. Body unchanged.
- **§ `git-workflow-and-versioning`:** a precedence comment added at the top saying this repo's branch naming and
  merge rules (`AGENTS.md`, `CONTRIBUTING.md`) win over the generic examples. Body unchanged.

Some upstream examples use TypeScript or web stacks; the practices apply to this Python repo as written.

`seat-task-start`, `experiment-run`, `stage-handover`, `gate-check`, `pr-ready` and `pr-review` were written for
this repo.
