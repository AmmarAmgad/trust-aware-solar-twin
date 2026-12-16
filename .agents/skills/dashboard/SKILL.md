---
name: dashboard
description: Open the editable dev dashboard on this laptop, up to date with dev, and share the board changes made in it as a small PR. Use when someone says "open the dashboard", "run the dashboard", "show the board", "dashboard", "share my board changes", "publish the board" or "stop the dashboard" or "restart the dashboard".
---

# Dev dashboard

The team board has two copies:

- **Editable (this laptop):** `plan_board.py serve` on <http://localhost:8765>. Changes are written to
  `docs/dashboard/plan-data.js` and `docs/plan-tasks.md` in this clone.
- **Online (view only):** <https://ammaramgad.github.io/trust-aware-solar-twin/>, republished by
  `.github/workflows/pages.yml` after every merge into `dev` that changes the board.

The editable copy reaches everyone only through a PR into `dev`. This skill does the three steps for the user:
update, open, share.

## 1. Update to the latest board

```bash
git fetch origin
git status --short --branch
```

- **On `dev`:** `git pull --ff-only`. Uncommitted board edits are kept; if the pull refuses because they clash,
  stop and offer to share them first (step 3). Never discard or stash them without asking.
- **On another branch** (usually a task branch): do not switch on your own. Tell the user the dashboard shows this
  branch's copy and how far `dev` is ahead (`git rev-list --count HEAD..origin/dev`). Offer to switch to `dev` if
  the tree is clean, or to carry on here if they are working on that task.

## 2. Open it (restarting an old server)

**Always restart a board server that is already running.** The page is read fresh from disk, but the server's
Python code stays as it was when it started, so a server started before the pull in step 1 serves new pages with old
code (for example an empty inbox). Stop whatever listens on port 8765 first:

```powershell
# Windows (PowerShell)
Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue |
  ForEach-Object { Stop-Process -Id $_.OwningProcess }
```

```bash
# macOS / Linux
lsof -ti :8765 | xargs -r kill
```

Say that an old server was restarted, if there was one. Then start it in the background, so it keeps serving while
the conversation goes on:

```bash
uv run python scripts/plan_board.py serve --open
```

It opens the browser. Give the user the link <http://localhost:8765> and say: pick your name in the sidebar, then
use the owner, status and gate controls (the badge reads **LIVE · editing on**). The inbox is the icon at the top
right.

## 3. Share the changes ("share my board changes")

```bash
git status --short docs/dashboard/plan-data.js docs/plan-tasks.md
uv run python scripts/plan_board.py check
```

- Nothing changed: say so and stop.
- **On a task branch, for that task** (took it, started it, marked it done): commit the two files there; they ride
  in the task's PR.
- **Otherwise:** branch from the updated `dev` (the edits come along), commit both files, push, open the PR into
  `dev`, give the link and stop:

```bash
git switch -c chore/board-<short-desc>          # e.g. chore/board-p0.1-ammar
git add docs/dashboard/plan-data.js docs/plan-tasks.md
git commit -m "chore(board): <what changed, e.g. P0.1 taken by Ammar>"
git push -u origin HEAD
gh pr create --base dev --title "chore(board): <what changed>" --body "<what changed>. Board-only change."
```

Write the PR checklist for this PR only (board check passes, the change matches what the user did). Merge only
when the user asks for this PR (AGENTS.md "Git and PRs"). After the merge the online copy updates by itself, and
everyone else gets the change the next time they open the dashboard.

If `plan-data.js` conflicts with another PR, do not edit it by hand: take `dev`'s version and redo the change with
`plan_board.py assign/start/done/gate`.

## 4. Stop it ("stop the dashboard")

Stop the background process you started. If it was started elsewhere, stop whatever listens on port 8765 (the
commands in step 2).
