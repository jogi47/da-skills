# ERIK profile

Applies to: `erik-workspace`

Facts seen on 12 December 2026, when the workspace repo replaced the git-ignored rules inside the product checkout.

## Layout

The person's workspace repo `~/tappable-repos/erik-workspace` (private GitHub `jogi47/erik-workspace`, branch
`jp-dev`, merged into `main` by the person) holds the rules, `.claude/`, plans, requirements, proposals, backlogs, manuals and the bookkeeping. The product repo, a pnpm and Turbo monorepo
(`apps/`, `packages/`, `infra/`, `tools/`), is checked out inside it at `erik-platform/` (git-ignored there; Azure
DevOps `Tappable/ERIK`), stays on `jp-dev` and clean. Every product change is made in a worktree at the
workspace's `tmp/worktrees/<topic>/erik-platform` and landed with the workspace's `scripts/worktree-land.mjs`;
`.claude/worktrees` is forbidden. All agent scratch is in the workspace `tmp/`. Sessions start in the
workspace and reach worktrees by absolute path, so transcript folder names say little about where work happened:
use `edits_by_area`.

## Rule sources and how they reach each repo

- `CLAUDE.md` at the workspace root is the only instruction file. It holds the working rules, the safety rules and
  a "Private working notes" section, and is committed to the workspace repo only.
- Project skills, hooks and `launch.json` are in the workspace's `.claude/`. Every permission rule and hook lives in
  the tracked `.claude/settings.json`; there is no `settings.local.json` (a `SessionStart` hook folds any new one into
  `settings.json`, and `scripts/settings.test.mjs` fails while one exists).
- `main-checkout-clean.py` reads commands literally: `git -C "$W" add` or `cd "$W" && git add` is refused as a change
  to the product checkout. Write the worktree path out in full.
- `docs/agents-context/` holds agent-only notes; agents may create files there freely. Raw client material is in
  `docs/project-context/` (git-ignored, backed up by `tappable-backups`). `agent-context.md` holds the private
  context (sources, source order, decisions, open points, call notes); the rules file keeps "The project in brief"
  and a pointer.
- Memory (`~/.claude/projects/-Users-jogimac-tappable-repos-erik-workspace/memory/`) loads beside the rules file and
  has restated rules that then drifted: check its branch and worktree notes against the Git section on every pass.
- `.claude/cli-tools.json` lists the rules file.
- Worktrees sit inside the workspace, so the folder walk reaches `CLAUDE.md` from them.

## READMEs and docs

- The code explainers live with the code, in `erik-platform/docs/readme-docs/` (indexed by its `README.md`), with
  `GLOSSARY.md` at the product repo root. They are written for a developer with only that repo: requirements,
  proposals and backlogs are named in words, never linked, and the person's own setup (`agent-test`, worker Macs,
  `.claude/`, skills, `CLAUDE.md`, plans, the feature map, the workspace) is never named. The product repo's
  `scripts/docs.test.mjs` fails on those names, dead links and `.md` names it does not hold; its own suites check
  the schema, user messages and AI prompt explainers against the code.
- The workspace keeps requirements, proposals, backlogs, manuals and its own `docs/readme-docs/erik-*.md` explainers
  of the agent setup; its `scripts/docs.test.mjs` checks proposals, that index and every link. Plans sit in
  `docs/implementation-plans/erik-platform/` or `workspace/`, each with `archive/` (`scripts/plans.test.mjs`).
- `docs/keep/` holds the ticket and requirement bookkeeping agents read instead of querying Azure DevOps.

## Changing instruction files here

- Workspace files (rules, `.claude/`, docs) are edited in place and committed on the workspace's `jp-dev` (Jigar merges it into `main`).
- Product READMEs change only in a worktree and land on `jp-dev` with `node scripts/worktree-land.mjs <topic>`, run
  in the workspace, in one step.
- Pointers run one way, from the rules file to the docs and the product README; nothing in the product repo points
  back.

## Agents that work here

Claude Code only; no Codex sessions. 317 sessions in the 30 days to 12 December, 281 started in the main checkout;
45 used subagents, which ran much of the checking. Since 10 December every tracked edit was made in
`tmp/worktrees/`; main-checkout edits were only to the git-ignored rules file of that time, which many sessions
changed. Those sessions started in `~/tappable-repos/erik-platform`, before the workspace existed.

## History options

`--also ~/tappable-repos/erik-platform --also ~/tappable-repos/erik`. Markers: `pnpm ex`, `test:affected`, `docs/implementation-plans/`,
`worktree:land`, `worktree-land.mjs`, `git worktree add`. The three workflows (plan first, test first, check from the outside with `pnpm ex`) and
`pnpm test:affected` landed between 2 and 6 December: compare sessions before and after with `--since`.

## By design: do not propose

- Moving rules or docs into the product repo: the person decided on 12 December that it keeps only its READMEs.
  Mention the Codex gap once, as a note.
- The "Private working notes" section stays the person's; propose moving parts of it to `docs/agents-context/` only when they
  are long and few tasks need them.
- `missing-path` entries for runtime files such as `.claude/main-checkout-open`.
- Classifier blocks for "Destructive or Unwanted Actions": almost all are commits in other repositories (`da-skills`)
  or ERIK commits from before `claude-branch-git.py`; not an instruction gap.
- Calls to tools named `bash` or `Grep`: model slips, not caused by an instruction.

## Project checks

- The rules file (299 lines after pass 2 on 12 December) is all always loaded: trims go to the docs (facts), local
  skills (procedures) or `docs/agents-context/` (private context and other agent-only notes).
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
