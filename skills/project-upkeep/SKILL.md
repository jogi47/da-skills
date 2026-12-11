---
name: project-upkeep
description: "Find every gap a project's recent changes left in the layers that support it, and log each one in the project's issue backlog without fixing anything. Reads what changed in each repository since the last pass, then checks the seed tool, the verification tool and its kept scenarios, the backend, run and product skills, the feature map, agent-test's project profile and agent-dev's project file, plus any product bug seen in the changed code. Each gap becomes a row in docs/issues-info-docs through maintain-issue-docs' own numbering; nothing else is edited. Profiles per project come from the workspace's .claude/cli-tools.json (its upkeep section). Use for /project-upkeep, when asked to check that a project's tools, map, scenarios and agent profiles are up to date, or on a schedule. Run only when the user types /project-upkeep or a scheduled task names this file."
disable-model-invocation: true
---

# Project upkeep

A project's supporting layers fall behind its code one change at a time: a new route with no kept scenario, a seed
profile agent-test still lists after it was renamed, a skill agent-dev loads that no longer exists. This pass finds
those gaps and writes them down. It fixes none of them. The issue backlog is the one list of what is out of date, and
the skills that own each layer fix the rows from there (see "Who fixes the rows").

## Edit scope

The pass writes exactly two things:

- new rows in the project's backlogs in `docs/issues-info-docs/` (or the folder `upkeep.issues` names), and a new
  backlog file when a row needs a type the folder lacks;
- the last-pass record, `tmp/skills/project-upkeep/state.json` in the workspace (git-ignored; if a `tmp/` clean-up
  removes it, the next pass falls back to the look-back window).

It never edits product code, tooling code, seed modules, scenarios, the feature map, any skill, the manifest,
agent-test or agent-dev, and it never edits or deletes an existing row: judging and removing rows is
`maintain-issue-docs`' job (`~/.claude/skills/maintain-issue-docs/SKILL.md`). Where the workspace's rules say how a
tracked file may be changed (ERIK: only in a worktree, landed on `jp-dev` in one step), the new rows follow them.

## Arguments

| Argument | Runs |
|---|---|
| (none) or `check` | the whole pass with commands whose `needs` is `none` or `db`; starts nothing |
| `check --live` | also the gap commands that need a running API or Docker, in one throwaway world the run skill chooses |
| `delta` | step 2 only: what changed since the last pass, with no rows written |
| `--days <n>` | with no last pass recorded, how far back to read (default 14) |

## Pass

The helper is `scripts/upkeep.py` in this skill's folder (`~/.claude/skills/project-upkeep/scripts/upkeep.py`). Keep
its output and the staging files in one scratch folder for the whole pass (the session's scratchpad, or the
workspace's git-ignored `tmp/`), never the system temp folder.

1. **Locate.** Walk up from the working directory to the folder holding `.claude/cli-tools.json`. Read its `upkeep`
   section; with none, stop and show the section to add from [references/profile.md](references/profile.md). Read the
   rule files the manifest's `rules` lists, and the `maintain-issue-docs` profile for this project
   (`~/.claude/skills/maintain-issue-docs/references/projects/`) for its columns and types. Run
   `git -C <repo> fetch origin` for each repository `delta` will read.
2. **Delta.** `upkeep.py delta <workspace> [--days N]`. It lists, per repository (the workspace, each tool's repo,
   `upkeep.repos`, agent-test and agent-dev), the commits and changed files since the recorded commit. When every
   repository shows no commits and the last pass is recorded, report "nothing changed since <date>" and stop. A
   repository with uncommitted changes has only its commits checked; say so in the report.
3. **Gaps.** `upkeep.py gaps <workspace> > <scratch>/findings.json` (exit 1 means it found something, not an error).
   It runs the feature map's check and every tool's `gap_report` command it may run, and adds mechanical findings: a
   suite skill missing or naming a path found nowhere, a runner entry that does not attach the run skill, agent-test's
   profile missing or older than a seed or launch change, agent-dev's project file missing or naming a skill or
   checkout that does not exist. Commands it could not run are listed under `unmeasured`. With `--live`, first follow
   the run skill (`suite.skills.run`) to start one throwaway world, pass `--needs none,db,api,docker`, put the world's
   name in place of each `<topic>` placeholder by running those commands yourself, and tear the world down at the end.
4. **Judge.** Go through [references/layers.md](references/layers.md) layer by layer, using the delta to choose what to
   read. For each mechanical finding, confirm it before keeping it: a path the reference checker could not find may be
   relative to a folder it did not try. Turn what the reports say into findings (an entry with commits after its
   `verified` date, a route in the delta that no kept scenario reaches). Read the changed product files for bugs and
   traps, and log one only with a `file:line` and a way to see it; a hunch is not a row. Add each confirmed gap to
   `findings.json` in the same shape, with a stable `key` (so the next pass recognises it) and the backlog prefix from
   the routing table in `maintain-issue-docs/references/backlog-format.md`. Delete the leads you rejected and list
   them in the report.
5. **Stage and number.** `upkeep.py stage <workspace> <scratch>/findings.json <scratch>/stage` writes one staging file
   per prefix, in each backlog's own column order, and skips a finding whose key is already in the backlog's Source
   column. For a prefix under `no_backlog`, create the backlog file as `backlog-format.md` shows and add it to the
   folder's README table. Then, in the folder the workspace rules allow you to write:
   `python3 ~/.claude/skills/maintain-issue-docs/scripts/issue_docs.py number <folder> <stage file> <PREFIX> --append`
   for each staging file, and `issue_docs.py lint <folder>`. A lint problem in a row or file you added means it does
   not stay: fix it and run lint again. Problems lint reports in rows or files that were there before are
   `maintain-issue-docs`' to fix; list them in the report and leave them.
6. **Wording.** Run `python3 ~/.claude/skills/writing-standard/scripts/check_writing.py <each changed backlog>` and
   reword any HARD or CUT finding in the rows you added (`~/.claude/skills/writing-standard/SKILL.md` has the rules).
7. **Land the rows** as `upkeep.issues_write` and the workspace's rules say. Where the backlog sits in another
   checkout (a worktree), pass `--issues <that folder>` to `stage` so it reads the same backlogs you append to.
   Run the repository's formatter on the backlog files before committing (ERIK's pre-commit hook refuses
   unformatted Markdown tables), and commit only those files, with a message such as
   `docs: log tooling gaps found by the upkeep pass`. Where the rules leave workspace files for the user, leave
   them uncommitted and say so.
8. **Record.** `upkeep.py record <workspace>` writes each repository's head commit as the last pass. Run it only after
   the rows have landed (or when there was nothing to log), so a failed pass is read again next time.

## Who fixes the rows

Rows carry `project-upkeep` and their key in the Source column. `backlog-worker`
(`~/.claude/skills/backlog-worker/SKILL.md`) works them, tooling rows before most others, and routes each to its
owner:

| Row is about | Fixed with |
|---|---|
| seed modules, kept scenarios, the CLI tools, the runner's integration | `maintain-cli-tools` |
| the feature map, the backend, run and product skills | `maintain-verification-skill-advanced` and the map's audit pass |
| agent-test's project profile or scenarios | agent-test's own rules, in its repository |
| agent-dev's project file | agent-dev's own rules (`agent-dev-maintain`) |
| a product bug or debt | the project's normal fix flow, or `dev-run` |
| a row that is now fixed | `maintain-issue-docs` removes it on its next sweep |

## Report

One block per layer in [references/layers.md](references/layers.md): rows added (ID and one line each), leads dropped
and why, commands not run (`unmeasured`, and why). Then the repositories read with their commit ranges, the backlog
files changed and whether they were committed, and anything started and stopped. Say plainly that nothing was fixed.

## Hard rules

- Nothing outside the edit scope is changed, even when the fix is one line. A gap found is a row.
- Never start a server, world or session without `--live`, and then only through the run skill's world row; stop
  what you started.
- Never write to a standing or shared database, and never run a gap command whose `needs` the pass cannot meet: list
  it as unmeasured.
- Row IDs come only from `issue_docs.py`; never number a row by hand.
- No secrets, tokens, prices, commercial terms or personal details in a row. In ERIK, Juniper people are named by role,
  except the seeded staff the project's rules allow.
- A finding from a subagent or an earlier report is checked against the code before it becomes a row.
