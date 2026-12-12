# Projects

What `parity.py audit` found in each known project on 12 December 2026, and the route for each. Rerun
the audit before acting: these lists age as the projects change.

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
the workspace `opencode.json` from Claude's files: MCP servers, ask and deny rules, skill ask rules and
`"instructions": ["CLAUDE.local.md"]`. `write` refuses here; change the generator, under the workspace's
own plan and commit rules, then run `python3 scripts/agent-policy/sync.py` and `sync.py --verify --integration`.

Gaps found:

- 7 of 8 PreToolUse hooks do not run in OpenCode: `shared-mcp-policy.py`, `git-npm-guard.py`,
  `claude-branch-git.py`, `worktree-finish-guard.py`, `secret-read-guard.py`, `aws-write-guard.py` and
  `sleep-guard.py`. Only `env-copy-guard.py` is ported, by `scripts/agent-policy/opencode-env-guard/`.
  Route: have `sync.py` copy `assets/claude-hooks-bridge/index.js` to `.opencode/claude-hooks-bridge/`,
  list that folder in `plugins` instead of the env guard (the bridge runs the env guard too), and add
  `.opencode/` to each exclusion it manages.
- `skillOverrides` (`defuddle: off`) is not turned into a `deny` rule; `manual_skills` reads only
  `disable-model-invocation`.
- Wording: `CLAUDE.md` names `preview_start`; the backend rules name `mcp__mongodb...` tools.
- CLAUDE-ONLY: three PostToolUse hooks (`git-npm-guard.py`, `test-scope-nudge.py`,
  `policy-copy-sync.py`) and the sandbox settings.

The instruction probe from `clubmatch-backend` loads the global file, the workspace `CLAUDE.md` and the
backend rule master, the same set Claude loads.

## Inspection Worx (`~/tappable-repos/inspection-worx-space`)

Route: `write`. Applied on 12 December 2026, the skill's first field trial; audit 60 GAPs to 0, and a
live OpenCode run got `env-guard.py`'s block message back.

- Instructions: the repository rules are nine `.claude/rules/*.md` files, each scoped with `paths:` to
  `inspection-worx-be/...` or `inspection-worx-fe/...` (and the same under `tmp/worktrees/*/`). They
  replaced the `CLAUDE.local.md` links to `repo-rules/` masters; at the time of the trial that move was
  another session's uncommitted change. `write` puts the five backend rules in
  `inspection-worx-be/opencode.json` and the four frontend ones in `inspection-worx-fe/opencode.json`;
  the root session loads all nine. The probe: root 11 files, backend 7, frontend 6, none missing.
- `Inspection%20Worx` is an empty legacy repository (only `.git`) and is not a session folder.
- 4 PreToolUse hooks through the bridge: `env-guard.py`, `claude-branch-git.py`,
  `worktree-finish-guard.py`, `scratch-rm.py`.
- 4 MCP servers (`postgres-dev`, `-stg`, `-prod`, `-dev-write`). Their commands read the connection from
  the Keychain or the Azure CLI, so the generated file holds no password. `postgres-dev-write` and
  `postgres-prod` are asks in Claude and become `postgres_dev_write_*` and `postgres_prod_*` asks.
- 113 permission rules, skill rules included.
- Wording proposal, not applied: `CLAUDE.md` line 136 names the Skill tool.

## ERIK (`~/tappable-repos/erik-workspace`)

No `opencode.json`. Route: `write`. `erik-platform` has no rule files of its own. Gaps found:

- 6 PreToolUse hooks: `block-raw-pr.mjs` in `.claude/settings.json`, and five in
  `.claude/settings.local.json` (`main-checkout-clean.py` twice, `block-discard.mjs`,
  `claude-branch-git.py`, `worktree-finish-guard.py`). The bridge reads both files.
- The ask and deny rules live in `.claude/settings.local.json` (force pushes, worktree removal,
  `agent-test` clean-ups); `write` converts them with the skill rules.
