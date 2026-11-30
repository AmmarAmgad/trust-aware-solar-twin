---
date: 2026-11-30
decided_by: Ammar (repo owner)
---

# `dev` is the working branch; `main` waits until the end

**Decision:** All work goes into `dev`. Feature branches start from `dev` and come back through a PR into `dev`
(green CI; reviews optional since `docs/decisions/0005`). `main` stays as the first commit until the project is finished; then
the repo owner opens one PR from `dev` into `main`.

**Why:** keep `main` as the clean, finished version and do all the in-progress work on `dev`.

**How to apply:** branch from `dev`, `gh pr create --base dev`, never target `main`. The pre-push hook blocks
direct pushes to both. A PR aimed at `main` is a mistake; retarget it to `dev`.

**Links:** `AGENTS.md` "Git and PRs", `CONTRIBUTING.md` section 2.
