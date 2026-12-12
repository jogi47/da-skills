# Inspection Worx profile

Applies to: `inspection-worx-space`, `inspection-worx-be`, `inspection-worx-fe`

Facts seen on 12 December 2026, not yet checked by a pass. The product is also called Veridate.

## Layout

The root is `~/tappable-repos/inspection-worx-space`, a git repository of its own with a personal origin outside the
client's project, holding docs, `repo-rules/`, `tools/` and the VS Code workspace. Product repos inside it:
`inspection-worx-be` (.NET API) and `inspection-worx-fe` (React portal, Flutter app, Playwright end-to-end tests).
`Inspection%20Worx` is an empty legacy repo. The client has access to the product repos.

## Rule sources and how they reach each repo

- Root `CLAUDE.md`, backed by `docs/readme-docs/veridate-workspace-guide.md` and the docs index
  `docs/readme-docs/README.md`.
- Repo and folder rules: `repo-rules/<repo>/<path>/rules.md` masters, linked as git-ignored `CLAUDE.local.md`
  symlinks at the repo root and in folders such as `InspectionWorx.API`, `apps/web`, `apps/mobile` and `e2e`, by
  `./repo-rules/link.sh`, which also sets skip-worktree on the stale committed `CLAUDE.md` files and installs the git
  hooks in `repo-rules/git-hooks/`.
- The committed `CLAUDE.md` files in the product repos are stale. `link.sh` marks them skip-worktree and deletes the
  working copy when it matches the committed one. One that is still on disk (on 12 December 2026,
  `inspection-worx-fe/apps/web/CLAUDE.md`) differs from the commit, and loads next to the `CLAUDE.local.md` beside it.
- Project skills in `.claude/skills/`; `.claude/cli-tools.json` lists the rule files.

## READMEs and docs

- The workspace has no root `README.md`; `docs/readme-docs/README.md` is its index, with the workspace guide and the
  domain glossary beside it.
- `inspection-worx-be/README.md` and `inspection-worx-fe/README.md` are committed to the client's repositories:
  only neutral reference facts go there, never internal wording or anything about the workspace.

## Changing instruction files here

- Edit the master in `repo-rules/`, never a symlink. Never commit the deletion of a committed `CLAUDE.md` in a product
  repo and never unset skip-worktree.
- No internal wording in anything committed to a product repo (git hooks enforce it); internal records stay in
  `docs/issues-info-docs/` in the workspace.
- The workspace repository commits straight to its default branch.

## Agents that work here

Claude Code. No Codex sessions were found. Where sessions start has not been measured yet: confirm it with
`sessions_by_start` before weighing the load chains.

## History options

Older transcripts sit under earlier folder names:
`--also ~/playgrounds/inspection-worx-space --also ~/tappable-repos/inspection-worx`. The second also matches the
standalone `inspection-worx-be` and `inspection-worx-fe` folders. Markers: `link.sh`, `dotnet test`, `fmt-changed`.

## By design: do not propose

- The root file's "Standing rules (repeated in every repo, restated here so they hold from this folder too)" section
  repeats the repo rules on purpose. Flag it only when a restatement differs from its master.
- The stale committed `CLAUDE.md` files in the product repos stay committed; propose nothing that commits their
  deletion.

## Project checks

- Folder rule files stack: an agent editing `apps/web` loads the root, `inspection-worx-fe/CLAUDE.local.md`,
  `apps/web/CLAUDE.local.md` and the stale `apps/web/CLAUDE.md` (694 lines in all). Check the stale file for rules
  that contradict the master, and propose running `link.sh` or settling the difference.
- A new worktree checks out the stale committed `CLAUDE.md` files and none of the git-ignored rule links, so an agent
  there loads old rules and misses the masters until the links are made. The root file says what to do right after
  creating a frontend worktree; check that it covers the backend too, and check sessions in worktree transcript
  folders (`*--claude-worktrees-*`, `*-tmp-worktrees-*`) for edits made under the stale rules.
- Client detail must stay out of every instruction or doc that reaches a product repo.

## Tools and servers to route

Postgres servers `postgres-dev`, `postgres-stg`, `postgres-prod` (read-only) and `postgres-dev-write`; the root
`.mcp.json` has all four, `inspection-worx-be/.mcp.json` only `postgres-dev`. Production is limited to read-only App
Insights or Log Analytics queries (the `app-insights-kql` skill) and the read-only database server. Traces come from
agent-test sessions and the manual `read-*-trace` skills.

## Past passes

None yet.
