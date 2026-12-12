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
- The local hooks, including `main-checkout-clean.py` and `block-discard.mjs`, are in `.claude/settings.local.json`;
  only `block-raw-pr.mjs` is registered in the committed `.claude/settings.json`.
- `main-checkout-clean.py` reads commands literally: `git -C "$W" add` or `cd "$W" && git add` is refused as a change
  to the main checkout. When landing a README change, write the worktree path out in full (seen 12 December).
- `jogi-docs/agents-context/` is the person's chosen home for agent-only content kept out of git; agents may
  create files there freely. Raw client material is in `jogi-docs/project-context/`. `agents-context/agent-context.md` holds the private context moved out of the rules file on
  12 December (sources, source order, decisions, open points, call notes); the rules file keeps "The project in
  brief" and a pointer.
- Memory (`~/.claude/projects/-Users-jogimac-tappable-repos-erik-platform/memory/`) loads beside the rules file and
  has restated rules that then drifted: check its branch and worktree notes against the Git section on every pass.
- `.claude/cli-tools.json` lists the rules file.
- Worktrees under `tmp/worktrees/` sit inside the checkout, so the folder walk reaches the root `CLAUDE.local.md`:
  agents there do get the rules.

## READMEs and docs

- `README.md` (about 325 lines) holds the stack, setup and commands and is the right home for reference facts the
  rules file repeats. `GLOSSARY.md` holds the domain words; `docs/readme-docs/README.md` indexes the explainers.
- These are committed: they must never name `CLAUDE.local.md` or `CLAUDE.md`, and they get no agent rules. They
  also get nothing from the person's own setup (`agent-test`, worker Macs, `.claude/` and `launch.json`, skills, the
  Claude apps, `tmp/worktrees/` habits): only facts a developer with a fresh checkout can use. Pass 2 moved
  `launch.json` server entries into `README.md`; that was wrong and is listed for removal.
- `jogi-docs/` is the git-ignored home for private material: `agents-context/` for agent notes (the target for
  moved private notes), `project-context/` for raw client material. `tmp/keep/` holds
  the ticket and requirement bookkeeping agents read instead of querying Azure DevOps.

## Changing instruction files here

- `CLAUDE.local.md`, `.claude/` and `jogi-docs/` are git-ignored and may be edited in place in the main checkout.
- Tracked files (README, docs) change only in a worktree and land on `jp-dev` with `pnpm worktree:land <topic>`, in
  one step.
- Pointers run one way, from the rules file to the README and docs.

## Agents that work here

Claude Code only; no Codex sessions. 317 sessions in the 30 days to 12 December, 281 started in the main checkout;
45 used subagents, which ran much of the checking. Since 10 December every tracked edit was made in
`tmp/worktrees/`; main-checkout edits were only to the git-ignored `CLAUDE.local.md`, which many sessions change.

## History options

`--also ~/tappable-repos/erik`. Markers: `pnpm ex`, `test:affected`, `docs/implementation-plans/`,
`worktree:land`, `git worktree add`. The three workflows (plan first, test first, check from the outside with `pnpm ex`) and
`pnpm test:affected` landed between 2 and 6 December: compare sessions before and after with `--since`.

## By design: do not propose

- Moving the rules into a committed `CLAUDE.md` or `AGENTS.md`, or into committed docs: the person decided against it.
  Mention the Codex gap once, as a note.
- The "Private working notes" section stays the person's; propose moving parts of it to `jogi-docs/agents-context/` only when they
  are long and few tasks need them.
- `missing-path` entries for runtime files such as `.claude/main-checkout-open`.
- Classifier blocks for "Destructive or Unwanted Actions": almost all are commits in other repositories (`da-skills`)
  or ERIK commits from before `claude-branch-git.py`; not an instruction gap.
- Calls to tools named `bash` or `Grep`: model slips, not caused by an instruction.

## Project checks

- The rules file (299 lines after pass 2 on 12 December) is all always loaded: trims go to the README (facts), local
  skills (procedures) or `jogi-docs/agents-context/` (private context and other agent-only notes).
- The worktree rule decides most first moves and sits at the top; the create and set-up steps live only in
  `local-run` section 4. Check that no skill says a worktree is needed only in some cases.
- Pull requests are on Azure DevOps, so the app's `ccd_pr` tools fail on them; the host prompt's advice to bind every
  pull request does not apply here.

## Tools and servers to route

No project MCP servers. The `local-run`, `seed-test-data`, `verify-api-change`, `verify-on-screen` and `feature-map`
skills, agent-test sessions for project `erik`, and the Azure DevOps skill for the QA handoff.

## Past passes

- 12 December 2026: trial pass 1 only (8 items, 2 handoffs); nothing applied. Proposal in
  `tmp/skills/tune-instructions/2026-12-12/`.
- 12 December 2026, pass 2: all 11 items applied (T1 to T11); E1, a `SessionStart` hook for the Node 24 path, handed
  to `/tune-permissions` and not yet run. Rules file 399 to 299 lines, memory index 21 to 17. Proposal and
  `decisions.json` in `tmp/skills/tune-instructions/`.
