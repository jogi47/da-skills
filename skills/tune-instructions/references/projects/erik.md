# ERIK profile

Applies to: `erik-platform`

Facts seen on 12 December 2026, corrected by the first trial pass the same day.

## Layout

One pnpm and Turbo monorepo at `~/tappable-repos/erik-platform` (`apps/`, `packages/`, `infra/`, `docs/`, `tools/`).
The main checkout stays on `jp-dev` and clean. Every change is made in a worktree at
`tmp/worktrees/<topic>/erik-platform`, inside the checkout; `.claude/worktrees` is forbidden (the older
`*--claude-worktrees-*` transcript folders predate that rule of 10 December). Agents stay in the main checkout and
reach the worktree by absolute path, so transcript folder names say little about where work happened: use
`edits_by_area`.

## Rule sources and how they reach each repo

- `CLAUDE.local.md` at the root is the only instruction file, git-ignored on purpose: the person does not want agent
  rules on the remote for now. It holds the working rules, the safety rules and a "Private working notes" section.
- Project skills in `.claude/skills/` are local too (listed in `.git/info/exclude`).
- The local hooks, including `main-checkout-clean.py` and `block-discard.mjs`, are in `.claude/settings.local.json`,
  not the shared settings.
- `.claude/cli-tools.json` lists the rules file.
- Worktrees under `tmp/worktrees/` sit inside the checkout, so the folder walk reaches the root `CLAUDE.local.md`:
  agents there do get the rules.

## READMEs and docs

- `README.md` (about 315 lines) holds the stack, setup and commands and is the right home for reference facts the
  rules file repeats. `GLOSSARY.md` holds the domain words; `docs/readme-docs/README.md` indexes the explainers.
- These are committed: they must never name `CLAUDE.local.md` or `CLAUDE.md`, and they get no agent rules.
- `jogi-docs/` is the git-ignored home for private material, the target for moved private notes. `tmp/keep/` holds
  the ticket and requirement bookkeeping agents read instead of querying Azure DevOps.

## Changing instruction files here

- `CLAUDE.local.md`, `.claude/` and `jogi-docs/` are git-ignored and may be edited in place in the main checkout.
- Tracked files (README, docs) change only in a worktree and land on `jp-dev` with `pnpm worktree:land <topic>`, in
  one step.
- Pointers run one way, from the rules file to the README and docs.

## Agents that work here

Claude Code only; no Codex sessions. About 300 sessions in the 30 days to 12 December, most started in the main
checkout; 45 used subagents, which ran much of the checking.

## History options

`--also ~/tappable-repos/erik`. Markers: `pnpm ex`, `test:affected`, `docs/implementation-plans/`,
`worktree:land`. The three workflows (plan first, test first, check from the outside with `pnpm ex`) and
`pnpm test:affected` landed between 2 and 6 December: compare sessions before and after with `--since`.

## By design: do not propose

- Moving the rules into a committed `CLAUDE.md` or `AGENTS.md`, or into committed docs: the person decided against it.
  Mention the Codex gap once, as a note.
- The "Private working notes" section stays the person's; propose moving parts of it to `jogi-docs/` only when they
  are long and few tasks need them.
- `missing-path` entries for runtime files such as `.claude/main-checkout-open`.

## Project checks

- The rules file (402 lines on 12 December) is all always loaded: trims go to the README (facts), local skills
  (procedures) or `jogi-docs/` (private context).
- The worktree rule decides most first moves and belongs near the top.
- Pull requests are on Azure DevOps, so the app's `ccd_pr` tools fail on them; the host prompt's advice to bind every
  pull request does not apply here.

## Tools and servers to route

No project MCP servers. The `local-run`, `seed-test-data`, `verify-api-change`, `verify-on-screen` and `feature-map`
skills, agent-test sessions for project `erik`, and the Azure DevOps skill for the QA handoff.

## Past passes

- 12 December 2026: trial pass 1 only (8 items, 2 handoffs); nothing applied. Proposal in
  `tmp/skills/tune-instructions/2026-12-12/`.
