# Projects

What `parity.py audit` found in each known project on 12 December 2026, and what was done. Rerun the
audit before acting: these lists age as the projects change. Each project's route, the differences it
keeps on purpose and its open decisions are in its profile, `profiles/<project>.json`, which the audit
reads; this file is the history behind them.

## Every project: the global layer

- `~/.claude/CLAUDE.md` reaches OpenCode (no `~/.config/opencode/AGENTS.md`).
- The global `block-dangerous-git` hook is already ported: `~/.config/opencode/plugins/block-dangerous-git.js`
  calls the same script.
- PERSONAL: the `writing-standard` publish hook (`publish_hook.py`) has no OpenCode port. Its matcher
  includes `Bash`, so publish commands run from OpenCode skip the writing check.
- Claude's `skillOverrides` turns `defuddle` off; OpenCode still offers it. `write` adds a `deny` rule per
  project.

## ClubMatch (`~/tappable-repos/clubmatch-workspace`)

The model the other projects follow. `scripts/agent-policy/sync.py` (with `mcp_policy.py`) already makes
the workspace `opencode.json` from Claude's files: MCP servers, ask and deny rules, skill ask and deny
rules (`disable-model-invocation` and `skillOverrides`), the five `.claude/rules/*.md` files as absolute
`instructions`, and the hook bridge. `write` refuses here; change the generator, under the workspace's own
plan and commit rules, then run `python3 scripts/agent-policy/sync.py` and `sync.py --verify --integration`.

Audit on 12 December 2026, after workspace commit a0bbf6e: GAP 0 (was 8).

- The bridge is a committed copy of `assets/claude-hooks-bridge/index.js` in
  `scripts/agent-policy/opencode-hooks-bridge/`, with `ROOT` three folders up; it replaced the env-guard
  plugin. A change to the asset must be copied there too; the workspace's `tests/test_hooks_bridge.py`
  runs the real hooks through it.
- Wording applied 12 December 2026: `CLAUDE.md` and the backend rules now say which tool name is Claude's
  and give the OpenCode way; audit CHECK 0. The empty leftover `opencode-env-guard/` folder was removed.
- All five repo rules load in every OpenCode session (EARLY in the probe); scoping them would need an
  `opencode.json` in each repo and worktree.
- CLAUDE-ONLY: three PostToolUse hooks (`git-npm-guard.py`, `test-scope-nudge.py`,
  `policy-copy-sync.py`) and the sandbox settings.

The instruction probe from `clubmatch-backend` loads the global file, the workspace `CLAUDE.md` and the
backend rule master, the same set Claude loads.

## Inspection Worx (`~/tappable-repos/inspection-worx-space`)

Route: `write`. Applied on 12 December 2026, the skill's first field trial; audit 60 GAPs to 0, and a
live OpenCode run got `env-guard.py`'s block message back.

- Instructions: the repository rules are nine `.claude/rules/*.md` files, each scoped with `paths:` to
  `inspection-worx-be/...` or `inspection-worx-fe/...` (and the same under `tmp/worktrees/*/`). `write` puts the five backend rules in
  `inspection-worx-be/opencode.json` and the four frontend ones in `inspection-worx-fe/opencode.json`;
  the root session loads all nine. The probe: root 11 files, backend 7, frontend 6, none missing.
- `Inspection%20Worx` is an empty legacy repository (only `.git`) and is not a session folder.
- 4 PreToolUse hooks through the bridge: `env-guard.py`, `claude-branch-git.py`,
  `worktree-finish-guard.py`, `scratch-rm.py`.
- 4 MCP servers (`postgres-dev`, `-stg`, `-prod`, `-dev-write`). Their commands read the connection from
  the Keychain or the Azure CLI, so the generated file holds no password. `postgres-dev-write` and
  `postgres-prod` are asks in Claude and become `postgres_dev_write_*` and `postgres_prod_*` asks.
- 113 permission rules, skill rules included.
- Wording applied 12 December 2026 (workspace commit b01074e): `CLAUDE.md` line 140 now says the Skill
  tool limit is Claude's; audit CHECK 0. The audit reads one line at a time, so "In Claude" must sit on
  the same line as the tool name.

Rerun on 12 December 2026, after the task-worktree commits (1903905): GAP 2, the new manual skills
`tappable-backups` and `task-worktree` had no skill ask. `write` changed only the root `opencode.json`;
audit GAP 0, probe unchanged (root 11, backend 7, frontend 6, none missing). The bridge now also blocks a
hand-typed `git worktree add` into `tmp/worktrees` and a plain `git worktree remove` through
`worktree-finish-guard.py`. Pass every folder to `probe` (root and both repos): with folder arguments it
probes only those.

## ERIK (`~/tappable-repos/erik-workspace`)

No `opencode.json`. Route: `write`. `erik-platform` has no rule files of its own. Gaps found:

- 6 PreToolUse hooks, all in the tracked `.claude/settings.json` (`block-raw-pr.mjs`,
  `main-checkout-clean.py` twice, `block-discard.mjs`, `claude-branch-git.py`,
  `worktree-finish-guard.py`).
- The ask and deny rules (force pushes, worktree removal, `agent-test` clean-ups) are in the same
  `.claude/settings.json`; `write` converts them with the skill rules.

12 December 2026, applied with `write`: 22 GAPs closed (6 bridged hooks, 10 shell ask and deny rules,
61 skill asks for the manual skills). Audit GAP 0; `opencode debug config` lists the root file from the
root and from `erik-platform`; the probe found nothing MISSING in either; the bridge blocked
`az repos pr create --help` directly and in a live `opencode run`. The SessionStart hook
`fold-local-settings.py` stays CLAUDE-ONLY. Run `probe` on `erik-platform` by name: with a folder
argument it probes only that folder.
