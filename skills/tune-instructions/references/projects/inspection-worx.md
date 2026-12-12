# Inspection Worx profile

Applies to: `inspection-worx-space`, `inspection-worx-be`, `inspection-worx-fe`

Facts checked by the pass of 12 December 2026 unless dated otherwise. The product is also called Veridate.

## Layout

The root is `~/tappable-repos/inspection-worx-space`, a git repository of its own with a personal origin outside the
client's project, holding docs, `.claude/rules/`, `repo-rules/git-hooks/`, `tools/` and the VS Code workspace. Product repos inside it:
`inspection-worx-be` (.NET API) and `inspection-worx-fe` (React portal, Flutter app, Playwright end-to-end tests).
`Inspection%20Worx` is an empty legacy repo. The client has access to the product repos.

## Rule sources and how they reach each repo

- Root `CLAUDE.md`, backed by `docs/readme-docs/veridate-workspace-guide.md` and the docs index
  `docs/readme-docs/README.md`.
- Repo and folder rules: nine files in the workspace's `.claude/rules/`, one per repo (`inspection-worx-be.md`,
  `inspection-worx-fe.md`) and one per project or app folder (`inspection-worx-be-api.md`, `inspection-worx-fe-web.md`
  and the rest). Each loads by its `paths:` globs once an agent reads a file under that folder, in the main checkout
  and under `tmp/worktrees/*/` alike. Nothing for agents sits inside a product repo: no `CLAUDE.local.md` and no link
  (since 12 December 2026). `repo-rules/` holds only the git hooks.
- The committed `CLAUDE.md` files in the product repos are stale (still on `dev`, `staging` and `main`; `jp-dev`
  dropped them on 12 December 2026). `repo-rules/git-hooks/install.sh`, run by the `post-checkout` hook on every
  checkout and `git worktree add`, marks them skip-worktree and deletes the working copy when it matches the
  committed one. A checkout made with the hook off can bring one back. Check for reappeared copies on every pass.
- The separate tracer repos were removed from the workspace on 11 December 2026 (commit 6538ec5); traces come from
  agent-test sessions. Any rule naming "the tracer" is stale.
- Project skills in `.claude/skills/`; `.claude/cli-tools.json` lists the rule files.

## READMEs and docs

- The workspace has no root `README.md`; `docs/readme-docs/README.md` is its index, with the workspace guide and the
  domain glossary beside it.
- `inspection-worx-be/README.md` and `inspection-worx-fe/README.md` are committed to the client's repositories:
  only neutral reference facts go there, never internal wording or anything about the workspace.

## Changing instruction files here

- Edit the rule file in the workspace's `.claude/rules/`. Never commit a `CLAUDE.md` or `AGENTS.md` to a product
  repo; on branches that still carry the stale copies, never unset skip-worktree.
- No internal wording in anything committed to a product repo (git hooks enforce it); internal records stay in
  `docs/issues-info-docs/` in the workspace.
- The workspace repository stays on `jp-dev`: any agent commits the task's own files there and pushes with
  `git push origin jp-dev`; the person merges `jp-dev` into `main` weekly.

## Agents that work here

Claude Code only: no Codex, OpenCode or T3 transcripts in the 30 days to 12 December 2026. 306 of 317 sessions
started at the workspace root, so the root `CLAUDE.md` chain is the one to weigh. Agents edit the product repos
mostly through worktrees under `tmp/worktrees/<topic>/<repo>` (76 sessions), by absolute path from a root-started
session: their transcripts sit in the root's transcript folder, not in a worktree folder, so the history helper's
`edits_by_area` shows them and the transcript-folder names do not.

## History options

Older transcripts sit under earlier folder names:
`--also ~/playgrounds/inspection-worx-space --also ~/tappable-repos/inspection-worx`. The second also matches the
standalone `inspection-worx-be` and `inspection-worx-fe` folders. Markers: `link.sh`, `dotnet test`, `fmt-changed`,
`agent-test`, `feature_map.py`, `local-run`.

## By design: do not propose

- The root file's "Standing rules (repeated in every repo, restated here so they hold from this folder too)" section
  repeats the repo rules on purpose. Flag it only when a restatement differs from its rule file.
- Agent instructions and plans stay out of the product repos: `jp-dev` holds no `CLAUDE.md` and no plan (12 December
  2026); the older branches lose theirs when `jp-dev` reaches them.
- The enforcement table lives in the guide's "Enforcement table" (since 12 December 2026), with a two-line pointer
  in the root; do not propose moving it back or out again.
- `inspection-worx-be/.mcp.json` holds only `postgres-dev` (the `copy-drift` finding): the root file says so.
- `missing-path` false findings: `api/v2` (a URL fragment the web rules forbid), `e2e/.auth/` (git-ignored, live
  session), `docs/local-development.md` in the frontend README (link text; the link target exists),
  `DataAccess/Tenancy` in the backend README (shorthand for `InspectionWorx.DataAccess/Tenancy`).

## Project checks

- Folder rule files stack: an agent editing `apps/web` loads the root, `inspection-worx-fe.md` and
  `inspection-worx-fe-web.md` from `.claude/rules/`. A stale committed `apps/web/CLAUDE.md` that reappears in a
  checkout loads beside them: check for one and for rules in it that contradict the rule files, and propose
  `./repo-rules/git-hooks/install.sh --worktree <path>`.
- Since 12 December 2026 the `post-checkout` hook in `repo-rules/git-hooks` runs `install.sh --worktree` on every
  checkout, so a new worktree loses the stale committed `CLAUDE.md` files. Worktrees made with the hook off still
  load them; check whether that gap shows in the history. The root file says what to do right after creating a
  frontend worktree; check that it covers the backend too. To measure it, scan every transcript for sessions with an
  Edit or Write under `tmp/worktrees/*/inspection-worx-{fe,be}/`, and compare the first such edit with the first
  load of a `.claude/rules/inspection-worx-*.md` file; the `Contents of …/tmp/worktrees/…/CLAUDE.md` system reminders
  show which stale files loaded. Before the change, on 12 December 2026: 76 sessions, all loaded stale files, 13
  edited before reading their repo rules.
- Client detail must stay out of every instruction or doc that reaches a product repo.

## Tools and servers to route

Postgres servers `postgres-dev`, `postgres-stg`, `postgres-prod` (read-only) and `postgres-dev-write`; the root
`.mcp.json` has all four, `inspection-worx-be/.mcp.json` only `postgres-dev`. Production is limited to read-only App
Insights or Log Analytics queries (the `app-insights-kql` skill) and the read-only database server. Traces come from
agent-test sessions and the manual `read-*-trace` skills.

## Past passes

- 12 December 2026: applied T1 (worktree rule first), T2 (stale web `CLAUDE.md` removed), T6 (tracer lines),
  T8 (branch naming level with the masters), T9 (ticket doc names `writing-standard`). Not chosen yet: T3 enforcement
  table move, T4 verification sections, T5 Swagger and prune moves, T10 to T12 outside the project. Later the same
  day: T7 (one branch and one PR per request, root and both masters) and E1 (`link.sh --worktree`, run by
  `repo-rules/git-hooks/post-checkout`), then T10 (memory note names `writing-standard`) and T11 (zsh `$O` trap in
  the `ado-work-items` recipes), then T3 to T5: the enforcement table, the Swagger block and the prune steps moved
  into the workspace guide, and the verification sections shortened. The root went from 320 to 251 lines. Last, T12:
  the global file says to use the Grep tool only when the tool list shows it. Every item of the pass is applied.
  Next pass: check whether calls to a missing Grep tool stop after 12 December 2026. Proposal and decisions under `tmp/skills/tune-instructions/`.
