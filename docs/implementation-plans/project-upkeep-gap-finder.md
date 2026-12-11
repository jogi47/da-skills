---
status: built
updated: 2026-12-11
evidence: 'ERIK rows on jp-dev b2f5bc3; ClubMatch and InspectionWorx rows uncommitted in their workspaces'
---

# One upkeep skill that finds every gap a project change leaves and logs it, without fixing anything

Read before starting: `skills/maintain-verification-skill-advanced/SKILL.md`, `skills/maintain-cli-tools/SKILL.md`
and its `references/manifest.md`, `skills/maintain-issue-docs/SKILL.md` with `references/backlog-format.md` and
`references/projects/`, each project's `.claude/cli-tools.json`, agent-test's `skills/test-session/projects/` and
`integrations/<project>/`, and agent-dev's `projects/` and `skills/dev-run/SKILL.md`.

## 1. What exists

Checked on 11 December 2026: da-skills at `d83a67e`, agent-test at `02ea9fa`, agent-dev at `2aeaaed`.

- **Per-project profiles already exist.** ERIK, ClubMatch and InspectionWorx each have `.claude/cli-tools.json` with
  a `suite` section that names the project's seed, backend, run and product skills and its feature map (path, check,
  closeout, audit procedure), and a `tools` list with the seed tool, the verification tool and agent-test as the
  `runner`. Each tool lists `gap_report`, `gap_sources` and `inventory` commands with what each `needs`. No manifest
  records when the project was last checked.
- **A conductor already exists, but it fixes.** `maintain-verification-skill-advanced` walks the layers in order
  (tools, backend skill, `local-run`, feature map, product skill, recorded traps). It edits the map and skills, runs
  live worlds and sessions, ships changes and, when the user types `fix`, can fix product code. `maintain-cli-tools`
  adds seed modules and scenarios. Both are heavy and are started one at a time.
- **The issue log exists.** `maintain-issue-docs` keeps `docs/issues-info-docs/` with one backlog per type and a
  `tooling` type (`TL-`) for seed data, scripts, CI and agent rules. ClubMatch and InspectionWorx have all six
  backlogs. ERIK has only functional and UX; its profile says to add a tooling file "only when a row needs one". Its
  `issue_docs.py` gives IDs (`next-id`, `number --append`) and checks the files (`lint`). ERIK's issue folder is
  tracked in the product repo, so a new row there needs a worktree and a landing on `jp-dev`.
- **agent-test holds its own copy of project facts** in three places: `skills/test-session/projects/<project>.md`
  (targets, services, credential keys, roles, seed profiles, helpers), `integrations/<project>/` (startup code,
  `agent-test.config.json`, seed hooks) and `scenarios/<project>/` (ClubMatch 4, InspectionWorx 1, ERIK none). For
  ClubMatch and InspectionWorx, the manifest's runner entry lists only `test-session` as an attached skill, not
  `local-run`.
- **agent-dev holds a project file per project** in `projects/<project>.json` (repositories, base branch, the
  workspace skills it loads and refuses), and `dev-run` picks repositories from the project's feature map. Only
  ClubMatch has a file; ERIK and InspectionWorx have none. No manifest names agent-dev.
- **Other upkeep skills run on their own:** `doc-tidy` (stale explainers), `maintain-formal-verification-skill`,
  `trap-hunt`, `project-manual`, `agent-workflow-map`, and the project-level `formal-models` and `translate-new-keys`.
- **Older copies are still linked:** `maintain-verification-skill` and `create-verification-skill`, which the
  advanced pair replaced.

## 2. What the change adds

A new manual global skill, `project-upkeep`, run as `/project-upkeep` from a project's workspace. It does one thing:
it reads what changed in the project since its last pass, checks every supporting layer against that change, and
writes each gap as a row in the project's issue log. It never edits product code, tooling code, the feature map,
skills, agent-test or agent-dev. The only files it writes are issue rows and its own last-pass record.

The way the pieces fit together afterwards:

- `project-upkeep` finds gaps and logs them.
- The issue log is the single list of what is out of date.
- The existing skills fix what is in that list when a person or agent-dev picks a row up: `maintain-cli-tools` for
  tooling rows on seed data and scenarios, the feature map skill for map rows, `maintain-verification-skill-advanced`
  for skill drift. Their manifests list the tooling backlog as a gap source, so a fixing pass starts from the logged
  rows.
- `maintain-issue-docs` stays the one skill that removes a row once its fix is merged.

**Layers the pass checks, in this order** (each from the manifest, so the same skill works for all three projects):

| Layer | What counts as a gap | Backlog |
|---|---|---|
| Change since last pass | The commits and changed files per repository since the recorded commit; this decides which layers below have work | none |
| Seed tool | A new role, state or table the changed code reads with no seed module; a feature map step marked "not seeded" | tooling |
| Verification tool | Routes added or changed with no kept scenario (`gap_report`, `impact`); scenarios that name a removed route | tooling |
| Scenarios in CI | A kept scenario that the CI job or `scenarios --affected` never runs | tooling |
| Backend, run and product skills | A command, flag, profile, port or launch entry the skill names that no longer exists (`check-skill-refs.py`, the tool's docs) | tooling |
| Feature map | A new route, screen or seed module not owned by an entry and not listed as unmapped; an entry citing a changed file whose `verified` date is older than the change | tooling |
| agent-test | A seed profile, role, credential key, service or target in `test-session/projects/<project>.md` or `integrations/<project>/` that the project no longer has, or a new one it lacks; the manifest's attached skills missing `local-run` | tooling, Repo `agent-test` |
| agent-dev | No `projects/<project>.json`; a skill it loads that no longer exists; a repository it names that moved | tooling, Repo `agent-dev` |
| Product code in the change | A bug, a trap or a mismatch with a recorded decision seen while reading the changed files | functional, UX, security or tech debt |
| Optional layers | Explainers, formal models, translations, manuals: only those the manifest's `upkeep.layers` lists, and only when the change touches what they cover | tech debt or tooling |

Two modes:

- `check` (the default) runs only commands whose `needs` is `none` or `db`, reads files and git, and logs rows. It
  starts nothing, so it is cheap enough to run on a schedule.
- `check --live` also brings up one throwaway world through the run skill for the gap commands that need a running
  API (for ERIK, `pnpm ex verify`), logs what fails, and tears the world down.

Out of scope: fixing any row, opening pull requests, setting up agent-dev for ERIK or InspectionWorx (logged as a
row instead), and changes to agent-test or agent-dev code.

## 3. Risks

- **Noise.** A gap finder that logs everything buries the useful rows. Check: every row cites `file:line` or a
  command and its output, rows are de-duplicated against the open backlog before numbering (same Area and Finding
  target), and the first real pass on each project is read row by row.
- **Two skills writing one backlog.** `project-upkeep` adds rows and `maintain-issue-docs` judges and deletes them.
  If both wrote freely, IDs and formats would drift. Check: `project-upkeep` writes only through `issue_docs.py`
  (`number --append`), never by hand, and runs `issue_docs.py lint` after writing; a failed lint means no rows land.
- **ERIK's main checkout must stay clean.** Its issue folder is tracked, so the pass must write in a worktree
  (`tmp/worktrees/upkeep/erik-platform`, branch `claude/upkeep`) and land on `jp-dev` in one step, or leave the
  staged rows in a git-ignored file for the user. Check: the `main-checkout-clean.py` hook would refuse a direct
  write, and the first ERIK pass is run end to end to see it go through the worktree.
- **The last-pass record.** If it is committed, every pass makes a commit; if it is lost, the next pass rereads
  everything. Check: keep it in a git-ignored file per workspace (`tmp/skills/project-upkeep/state.json`), and when it is
  missing, fall back to the last 30 days and say so in the report.
- **Shared skills.** Editing `maintain-cli-tools`, `maintain-verification-skill-advanced`, `maintain-issue-docs`
  and `plan-work` changes behaviour in every project. Check: the change to each is shown per project to Jigar before
  it is made, as his standing rule for shared skills asks.
- **Product rules.** No row may carry prices, commercial terms or a person's private details, and Juniper people are
  named by role only in ERIK's committed files. Check: `issue_docs.py lint` (emails, tokens) and the writing checker
  on every backlog the pass touched.

## 4. Skills

| Skill | Where | The rule to follow |
| --- | --- | --- |
| `codebase-design` (manual) | Step 2 | Keep `upkeep.py` to three commands (`delta`, `gaps`, `record`) over the manifest; layer details live in a reference file, not in branches in the script. |
| `agent-proof-architecture` | Steps 2, 6 | One writer per value: issue IDs only from `issue_docs.py`, the last-pass record only from `upkeep.py record`; the new `upkeep` manifest section is read by one skill. |
| `tdd` (manual) | Step 3 | Write one failing test per `upkeep.py` command against a fixture workspace before the command exists. |
| `code-comments` | Steps 3, 4 | No comments except the why; run the checker on the script before committing. |
| `writing-standard` (manual) | Steps 2, 5, 9 | The skill text, the reference files and every row written in the proof runs pass `check_writing.py`. |
| `maintain-issue-docs` (manual) | Steps 3, 8 | Rows follow `backlog-format.md` routing and the project profile's columns; IDs only from `next-id` and `number`. |
| `local-run` (ERIK project skill) | Step 8 | The `--live` proof takes the run skill's world row; nothing starts against the standing `erik` database. |
| `principle-prove-it-works` | Step 8, Review | Proof is a real pass on each project with the rows it wrote, read back, not the unit tests alone. |

## 5. Steps

- [x] 1. Show Jigar the per-project effect of the four shared-skill edits (steps 5 to 7) and get his go before
  starting them.
- [x] 2. Write `skills/project-upkeep/SKILL.md` (manual, `disable-model-invocation: true`) with the pass, the two
  modes, the edit scope (issue rows and the state file only) and the hard rules; put the per-layer checks in
  `references/layers.md` and the `upkeep` section's fields in `references/profile.md`; the row-writing steps sit
  in SKILL.md steps 5 to 7. (skills: codebase-design, agent-proof-architecture, writing-standard)
- [x] 3. Write `skills/project-upkeep/scripts/upkeep.py` with tests in `tests/`: `delta`, `gaps`, `stage` (findings to
  staging rows in each backlog's own columns, skipping keys already logged) and `record`. Four commands, not three:
  staging needed its own command so dedup and column order live in code. (skills: tdd, code-comments,
  maintain-issue-docs)
- [x] 4. Add the `upkeep` section to `maintain-cli-tools/references/manifest.md` as one row pointing at
  `project-upkeep/references/profile.md`. `check-manifest.py` is unchanged: it ignores top-level fields it does not
  know, so the section passes as it is. (skills: tdd, code-comments)
- [x] 5. Point `maintain-cli-tools` and `maintain-verification-skill-advanced` at the tooling backlog as their first
  gap source, and say in both that `project-upkeep` is the finder and they are the fixers. (skills: writing-standard)
- [x] 6. Change the ERIK profile in `maintain-issue-docs/references/projects/erik.md` to include the tooling type
  (`TL-`), and list `project-upkeep` rows as a source in `references/sources.md`. (skills: agent-proof-architecture)
- [x] 7. Add `project-upkeep` to `plan-work/references/skill-map.md` under "Not for plans", to `skills-status.md`
  and to the README list; link it from `~/.claude/skills` and `~/.agents/skills`.
- [x] 8. Fill the `upkeep` section in the three manifests (ERIK in place, as `.claude/` is git-ignored; ClubMatch and
  InspectionWorx left uncommitted in their workspaces), then prove: one `check` pass per project. The
  `check --live` pass on ERIK was not run (see Review). (skills: local-run, maintain-issue-docs,
  principle-prove-it-works)
- [x] 9. Run `check_writing.py` on the new skill files and on each backlog the proof runs touched; fill the Review.
  (skills: writing-standard)
- [ ] 10. With Jigar's go only: retire `maintain-verification-skill` and `create-verification-skill` (both
  symlinks removed, `git mv` to `skills/retired/`), and set up a weekly scheduled `check` pass per project.

## 6. How it will be proved

- **Unit tests** for `upkeep.py` against a fixture workspace with a manifest, a fake feature map, a fake agent-test
  profile and a two-commit git history: `delta` lists only the second commit's files; `gaps` reports an unmapped
  route, a missing seed profile in the agent-test profile and a missing agent-dev project file; `record` writes the
  head commit and a second `delta` is empty.
- **ERIK `check` pass** on `jp-dev` as it is: expected rows include "agent-dev has no ERIK project file" (tooling,
  Repo agent-dev) and any route `pnpm ex check ledger` reports. The rows are read back from
  `tooling-issues-backlog.md` in the worktree, `issue_docs.py lint` is clean, and a second `check` straight after
  logs nothing new.
- **ClubMatch and InspectionWorx `check` passes**: expected rows include the runner entry that does not attach
  `local-run` and, for InspectionWorx, no agent-dev project file. Each project's `lint` is clean.
- **ERIK `check --live`**: one world from `local-run`'s world row, `pnpm ex verify` run once, the world torn down,
  and `agent-test status` and the world list show nothing left running.
- **No other writes**: `git status` in every repository the pass read shows only the backlog rows (and, in ERIK,
  only in the worktree), and `tmp/skills/project-upkeep/state.json` holds the commits read.

## 7. Review

- **Ran:** `python3 -m unittest discover -s tests` in `skills/project-upkeep` (13 tests, full suite for the skill,
  passing) and in `skills/maintain-issue-docs` (full suite, passing after the profile change).
  `check-manifest.py` on all three manifests (ok). `check_comments.py` on the script and tests (0 findings).
  `check_writing.py` on the new skill files and the plan (no HARD or CUT; the flags left in `README.md`,
  `maintain-cli-tools/SKILL.md` and `maintain-verification-skill-advanced/SKILL.md` are on lines this change did
  not touch). A `check` pass on each project: `delta`, `gaps`, judging, `stage`, `issue_docs.py number --append`
  and `lint`, `record`.
- **Proof:** ERIK: 6 rows (TL-001 to TL-006) in a new `tooling-issues-backlog.md`, written in the worktree
  `tmp/worktrees/upkeep/erik-platform`, formatted, committed as `b2f5bc3` and landed on `jp-dev` (equal to
  `origin/jp-dev` afterwards, main checkout clean); 3 skill-path leads and 2 map warnings dropped after reading
  the code. ClubMatch: 1 row (TL-017); 4 skill-path leads and 1 ledger line about `/documentation` dropped.
  InspectionWorx: 4 rows (TL-063 to TL-066); 14 skill-path leads (machine paths, build folders, files relative to
  other folders) and the agent-test profile lead (the new `productsExtendLife` login reaches sessions through the
  credentials file; the profile lists example paths only) dropped. On each project a second `stage` with the same
  findings staged nothing and skipped every key, and `delta` after `record` showed no commits. `lint` reported no
  problem in any added row or file.
- **Not covered:** the `check --live` pass (no world was started; ERIK's `pnpm ex verify` and ClubMatch and
  InspectionWorx's Docker-backed scenario reports are listed as unmeasured). Reading the changed product code for
  bugs on the first pass: ERIK had about 170 API commits in the window, ClubMatch and InspectionWorx several
  hundred per repository, too many to judge in one proof run. The weekly schedule (step 10).
- **Left open:** step 10 (retiring the two older verification skills and the weekly schedule) waits for Jigar.
  ERIK's older backlogs have no front matter and FN-019 to FN-021 sit after FN-022; `lint` reports them and the
  next `maintain-issue-docs` sweep fixes them. Whether the pass may later correct wording-only drift itself.
  Whether agent-dev's intake should read tooling rows as a work source. The ClubMatch and InspectionWorx rows and
  manifest sections are uncommitted in their workspaces for Jigar.
- **Kept:** `upkeep.py` and its 13 tests; the `upkeep` section in three manifests; ERIK's tooling backlog. Bugs the
  real runs found and the tests now hold: a repository younger than the window listed no files, duplicate keys
  per path, the state file outside a git-ignored folder, backlogs without a Source column re-logging the same gap,
  no way to read backlogs from a worktree, and a `workspace` repo label giving an unknown commit. Skills used:
  plan-work, tdd, code-comments, writing-standard, maintain-issue-docs, principle-prove-it-works; codebase-design
  and agent-proof-architecture were applied from their rules in the Skills table without loading them, and
  local-run was not needed because no world was started.
