# ClubMatch profile

Applies to: `clubmatch-workspace`, `clubmatch-backend`, `clubmatch-user-frontend`, `clubmatch-admin-frontend`,
`clubmatch-app`, `Clubmatch-webiste`, `clubmatch-cicd`

Facts seen on 12 December 2026, corrected by the first trial pass the same day.

## Layout

The root is `~/tappable-repos/clubmatch-workspace`, a git repository of its own that holds no application code. Six
product repos sit inside it, each its own git repository: backend, user portal, admin console, Flutter app, public
website and CI/CD. Worktrees go under `tmp/worktrees/<topic>/<repo>`.

## Rule sources and how they reach each repo

- Root `CLAUDE.md` (the workspace rules) and `docs/readme-docs/` (explainers, indexed in its `README.md`).
- Repo rules: `repo-rules/<repo>/rules.md` is the master; `<repo>/CLAUDE.local.md` is a git-ignored symlink to it.
  `clubmatch-cicd` has none. `Clubmatch-webiste/AGENTS.md` is a short committed file of the website repo's own.
- "Knowledge flows one way": a repo master may never name the workspace, its docs or its conventions. A master can
  therefore only drop text the root already carries; it cannot point to the root.
- `scripts/agent-policy/sync.py` creates the symlinks, copies the workspace `.mcp.json` to every repo and into
  `opencode.json`, and turns the ask and deny entries of `.claude/settings.json` into OpenCode rules. The workspace
  files are the source; each repo's `.claude/settings.json` and `.mcp.json` are copies.
- Project skills in `.claude/skills/`. `.claude/cli-tools.json` lists the rule files in its `rules` key.

## READMEs and docs

- The workspace has no root `README.md`; `docs/readme-docs/README.md` is its index and plays that part.
- Each product repo has its own `README.md` (53 to 250 lines). They are committed to the product repos, so moved
  text must be neutral reference facts, and they cannot name the workspace.
- `ci/README.md` describes the CI folder.

## Changing instruction files here

- Edit `repo-rules/<repo>/rules.md`, never the symlink. Never hand-edit a repo `.mcp.json` or `opencode.json`; change
  the workspace file or `sync.py` and run it.
- A hook blocks printing files that hold credentials (`.env*`, `.mcp.json`, `opencode.json`): use the helper's
  summary to see them.
- The workspace repository commits straight to its default branch; product repos take changes through pull requests.

## Agents that work here

- Claude Code (desktop app and CLI) does nearly all the work. 457 of 463 sessions in the 30 days to 12 December
  started in the workspace root, so the root chain plus memory (338 + 122 lines) is the load that matters; repo rules
  arrive only when an agent reads a file in that repo.
- T3 Code runs children here, some on non-Claude models (156 `t3-code` calls); their transcripts are not read.
- No Codex CLI sessions.

## History options

`--also ~/tappable-repos/clubmatch` (the earlier `clubmatch/<repo>` layout). Markers: `wt-deps`, `worktree finish`,
`agent-test start`, `npm test`.

## By design: do not propose

- `opencode.json` `instructions` naming `CLAUDE.local.md`: `sync.py` sets it so each repo's OpenCode session finds its
  own link.
- Copies of `settings.json` and `.mcp.json` across the repos: `sync.py` owns them. Drift from the workspace source
  is a finding (`hook-gap`, `copy-drift`), fixed by changing `sync.py` or running it.
- The root file's environment and database sections are long because the auto-mode lists and MCP servers depend on
  them; move detail out, keep the rule lines.

## Project checks

- Worktrees under `tmp/worktrees/<topic>/<repo>` load the workspace `CLAUDE.md` but never the repo master: the
  `CLAUDE.local.md` link is git-ignored and sits in the main repo folder, not above the worktree. In the 30 days to
  12 December, 89 sessions made about 1,900 edits there. Check whether the worktree recipe (`wt-deps` or `sync.py`)
  now creates the link.
- The repo masters restate root rules; restated blocks drift (on 12 December the backend master and the root gave
  different counts of enabled cron jobs). Compare each restated block with the root before proposing to drop it, and
  weigh whether T3 children working inside a repo need the restatement.
- The six repo settings copies lacked the workspace's `worktree-finish-guard.py` hook on 12 December (`hook-gap`).

## Tools and servers to route

MongoDB servers `mongodb-local` (writable), `mongodb-dev`, `mongodb-stag`, `mongodb-prod` (read-only) and
`mongodb-dev-write` (prompts on every call); their rules are in the root file and
`docs/readme-docs/clubmatch-mongodb-mcp.md`. agent-test sessions through the global `test-session` skill and the
workspace's `local-run` skill. The browser pane and the iOS simulator are the main checking tools in the history.

## Past passes

- 12 December 2026: trial pass 1 only (10 items, 4 handoffs); nothing applied. Proposal in
  `tmp/skills/tune-instructions/2026-12-12/`.
