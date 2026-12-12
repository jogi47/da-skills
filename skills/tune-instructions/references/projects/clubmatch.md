# ClubMatch profile

Applies to: `clubmatch-workspace`, `clubmatch-backend`, `clubmatch-user-frontend`, `clubmatch-admin-frontend`,
`clubmatch-app`, `Clubmatch-webiste`, `clubmatch-cicd`

Facts seen on 12 December 2026, corrected by the first trial pass and by pass 2 the same day.

## Layout

The root is `~/tappable-repos/clubmatch-workspace`, a git repository of its own that holds no application code. Six
product repos sit inside it, each its own git repository: backend, user portal, admin console, Flutter app, public
website and CI/CD. Worktrees go under `tmp/worktrees/<topic>/<repo>`.

## Rule sources and how they reach each repo

- Root `CLAUDE.md` (the workspace rules) and `docs/readme-docs/` (explainers, indexed in its `README.md`).
- Repo rules: `.claude/rules/<repo>.md` in the workspace, one per repo, loaded by its `paths:` front matter
  (`<repo>/**` and `tmp/worktrees/*/<repo>/**`) once an agent reads a file there, in the main checkout and every
  worktree alike. Nothing is linked into a repo and no repo holds a `CLAUDE.local.md` (since 12 December 2026).
  `clubmatch-cicd` has none. `Clubmatch-webiste/AGENTS.md` is a short committed file of the website repo's own.
- "Knowledge flows one way": a repo rule file may never name the workspace, its docs or its conventions. It can
  therefore only drop text the root already carries; it cannot point to the root.
- `scripts/agent-policy/sync.py` lists the rule files in `opencode.json` by absolute path, copies the workspace
  `.mcp.json` to every repo and into `opencode.json`, and turns the ask and deny entries of `.claude/settings.json`
  into OpenCode rules. The workspace files are the source; each repo's `.claude/settings.json` and `.mcp.json` are
  copies.
- Project skills in `.claude/skills/`. `.claude/cli-tools.json` lists the rule files in its `rules` key.

## READMEs and docs

- The workspace has no root `README.md`; `docs/readme-docs/README.md` is its index and plays that part.
- Each product repo has its own `README.md` (53 to 280 lines). They are committed to the product repos, so moved
  text must be neutral reference facts, and they cannot name the workspace. Since pass 2 each README's Scripts (app:
  Commands and Toolchain) section is the one home for commands, ports, CI Node version and formatting; the rule
  files only point to it.
- `ci/README.md` describes the CI folder.

## Changing instruction files here

- Edit `.claude/rules/<repo>.md` in the workspace. Never hand-edit a repo `.mcp.json` or `opencode.json`; change
  the workspace file or `sync.py` and run it.
- A hook blocks printing files that hold credentials (`.env*`, `.mcp.json`, `opencode.json`): use the helper's
  summary to see them.
- The workspace repository stays on `jp-dev`: any agent commits the task's own files there and pushes with
  `git push origin jp-dev`; the person merges `jp-dev` into `master` weekly. Product repo
  README changes go straight onto `jp-dev` (the person's working branch, no CI) and are pushed with
  `git push origin jp-dev`; the person merges `jp-dev` to `dev` later. Each portal commit runs `npm run lint` through
  husky, so a lint error already on `jp-dev` blocks a README commit.

## Agents that work here

- Claude Code (desktop app and CLI) does nearly all the work. 457 of 463 sessions in the 30 days to 12 December
  started in the workspace root, so the root chain plus memory (321 + 122 lines after pass 2) is the load that
  matters; repo rules arrive only when an agent reads a file in that repo.
- T3 Code runs children here, some on non-Claude models (156 `t3-code` calls); their transcripts are not read.
- No Codex CLI sessions.

## History options

`--also ~/tappable-repos/clubmatch` (the earlier `clubmatch/<repo>` layout). Markers: `wt-deps`, `worktree finish`,
`agent-test start`, `npm test`, `.claude/rules/` (whether a worktree session read its repo rules; before 12 December
2026 the marker was `CLAUDE.local.md`).

## By design: do not propose

- `opencode.json` `instructions` naming all five `.claude/rules/*.md` files: `sync.py` sets them, so every OpenCode
  session loads all five rule files.
- Copies of `settings.json` and `.mcp.json` across the repos: `sync.py` owns them. Drift from the workspace source
  is a finding (`hook-gap`, `copy-drift`), fixed by changing `sync.py` or running it.
- The root file's environment and database sections are long because the auto-mode lists and MCP servers depend on
  them; move detail out, keep the rule lines.
- The memory index repeats some root rules. The person keeps it that way (T13 declined on 12 December): do not
  propose trimming it.
- Each repo rule file keeps a "Git operations" section marked as a restatement, for agents and T3 children that start
  inside a repo. Keep it in step across the five rule files; do not propose dropping it.
- The plan review labels (`Ran`, `Proof`, `Not covered`, `Left open`, `Kept`) are defined only in each rule file's
  "Primary workflow" step, and `feature_map.py` (`REVIEW_FIELDS`) checks them. They cannot move to the root.

## Project checks

- Worktrees under `tmp/worktrees/<topic>/<repo>` get the repo rules through the `tmp/worktrees/*/<repo>/**` glob in
  each rule file's `paths:` (since 12 December 2026). Before pass 2, 107 of 133 worktree sessions read their rules by
  hand and 26 never did. Check that worktree sessions since then show the rule file loading before their first edit,
  and that no worktree holds a `CLAUDE.local.md` or a committed `CLAUDE.md`.
- Pass 2 dropped from the rule files the plan steps, exemptions, destructive-operations and approval blocks the root
  carries, and the backend's MongoDB server list and dated cron count. Watch for restated blocks creeping back.
- The six repo settings copies lacked the workspace's `worktree-finish-guard.py` hook on 12 December (`hook-gap`).

## Tools and servers to route

MongoDB servers `mongodb-local` (writable), `mongodb-dev`, `mongodb-stag`, `mongodb-prod` (read-only) and
`mongodb-dev-write` (prompts on every call); their rules are in the root file and
`docs/readme-docs/clubmatch-mongodb-mcp.md`. agent-test sessions through the global `test-session` skill and the
workspace's `local-run` skill. The browser pane and the iOS simulator are the main checking tools in the history.

## Past passes

- 12 December 2026: trial pass 1 only (10 items, 4 handoffs); nothing applied. Proposal in
  `tmp/skills/tune-instructions/2026-12-12/`.
- 12 December 2026: pass 2 applied T1 to T12, T14 and T15; T13 declined. Root 338 to 321 lines, masters 1,347 to
  1,166. Proposal and before-and-after inventories in `tmp/skills/tune-instructions/2026-12-12-pass2/`.
