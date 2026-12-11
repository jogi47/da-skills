---
name: maintain-issue-docs
description: Keep a project's known-issues folder (docs/issues-info-docs) current - one backlog file per issue type (functional, UX, security, environment, tooling, tech debt), outstanding issues only. Sweeps every place issues get written down (bug hunt runs, tester and review reports, session reports and task notes in the gitignored tmp/ folder, plans, archived reports, session notes), adds what is new with its detail copied in, deletes every row whose fix is merged or whose issue no longer happens in the code, re-files rows under the right type, and builds or rebuilds the folder from scratch when it is missing or messy. An organiser only - reads code, git and reports to judge each row, never runs the app or tests and never fixes anything. Use when asked to tidy, rebuild, refresh or sweep the known issues, after a bug hunt, tester run or review, before planning a sprint or release, or when a session ends with issues it did not fix. Has profiles for Clubmatch, ERIK and Inspection Worx.
disable-model-invocation: true
---

# Maintain issue docs

A project's known issues live in one folder, `docs/issues-info-docs/`, in the workspace (never in a product
repo the client or other vendors can read). It holds a README with the rules and one backlog file per issue
type. Every row is an issue that still needs work or a decision. Nothing else lives there except `archive/`,
which keeps the reports the rows came from.

This skill is the folder's organiser. It finds issues wherever agents and people wrote them down, files them
under the right type, keeps each row's facts current, and deletes rows that are done. It does not test,
reproduce or fix anything: it reads code, git history, pull requests, tickets and reports, and leaves running
the product to the verify and bug-hunt skills.

Formats, columns, statuses and the README template: [references/backlog-format.md](references/backlog-format.md).
Where issues hide and how to judge each one: [references/sources.md](references/sources.md). Project profiles
(types, repos and base branches, where reports land, glossary, local rules) are in `references/projects/`; read
the one for the project first. A project with no profile gets one written in the same change, from what
`scan` and the project's rule files show.

## Modes

| Situation | Mode |
|---|---|
| No folder, a folder of loose reports, or backlogs that no longer follow the format | **Build**: create or rebuild the whole folder |
| Backlogs exist and follow the format | **Sweep**: add the new, delete the done and the obsolete, recheck the rest |
| "Which rows are still relevant?", or a read-only look before a sweep | **Check**: a verdict per row, no edits |
| "Add this issue" in the middle of other work | **Add**: one row, by the format, with `next-id` |

## The script

`scripts/issue_docs.py`, Python 3 standard library and `git`. Run it with `python3 -I <this skill>/scripts/issue_docs.py`.
It never runs a git write other than `git mv` in `archive`, and never commits.

| Command | Does |
|---|---|
| `mark-run <run> BUG-001=FN-031 ...` | Records a bug hunt run as taken in: writes `swept.json` in the run folder with each bug's row ID or the reason it has none, and refuses a list that leaves a bug out (`sources.md`, "Bug hunt runs") |
| `scan <root>` | Lists candidate sources newer than the folder's last sweep, and every bug hunt run without `swept.json` whatever its date: bug hunt runs (`bugs.json`), reports and notes under `tmp/`, plans with open items, files in the issues folder that are not backlogs. Prints path, date, kind and how many issue-like lines each holds; skips drafts (PR bodies, prompts, briefs, ticket comments, what-if logs). `--all` ignores the last sweep date; `--group` prints counts per folder, for splitting the reading |
| `lint <folder>` | Checks every backlog: frontmatter, required columns, ID prefix matches the file, IDs unique, never reused and not skipped (from git history), status in the set, no "fixed" or "done" rows, no `tmp/` paths, no emails, phone numbers or tokens in any row, every backlog listed in the README. A clean `lint` covers the `tmp/` and personal-data checks: no separate search is needed |
| `next-id <folder> <PREFIX>` | The next free number for a prefix, counting every ID the folder's git history has ever held |
| `number <folder> <stage> <PREFIX> [--append]` | Takes the `\| ? \|` rows of a staging file, sorts them High first and gives each the next free ID. Prints them; `--append` adds them to the prefix's backlog and sets its `updated:` date |
| `archive <folder> <file...>` | Moves reports into `archive/` (`git mv`, or a plain move when untracked) and lists every file in the repo that still names them, so the links can be rewritten |
| `stats <folder>` | Rows per file, severity and status, for the summary |
| `stale <folder> --base <ref>` | For each row, the files it cites (in backticks) that changed or were deleted on `<ref>` since the row was last edited or the folder last swept, with the commits. `recheck` rows go first, then rows that cite no file (judge them by area), then `unchanged`. `--repo <dir>` when the code is in another repo: run it once per repo. A shortlist to judge, never a verdict: a changed file may leave the issue as it was |
| `init <folder> --profile <name>` | Writes the README (title, scope, decision rule from the profile's `init` block, `swept: never`) and empty backlog files for the profile's types. Refuses to overwrite an existing file. `--project <title>` without a profile |

After changing the script, run its tests from this skill's folder: `python3 -m unittest discover -s tests`.

## Build

1. **Read the profile** and the project's rule files on where docs live. Fetch every repo the profile names:
   the checkouts often sit on a working branch, and rows are judged against `origin/<base>`. Then
   `scan <root> --all --group`.
2. **Gather** every open issue from every source `scan` lists and from `references/sources.md`'s manual list
   (session notes and memory, plans' open questions). Large projects: split the sources between read-only
   helpers with [references/helper-brief.md](references/helper-brief.md), one group per helper. Each helper
   returns staged rows with `?` IDs, the issues it dropped as fixed, ticket numbers cited, and the sources it
   did not read.
3. **Judge and merge** the staged rows as `references/sources.md` describes: still in the code at the base
   head, already fixed (drop it), a duplicate (merge, keeping every source), or not checkable from code
   (Unchecked, saying what to run). Tickets are not checked in a Build: list the numbers cited in the summary,
   or read their state with the profile's `ado.py show` when the person asks.
4. **Write** the folder: `init --profile <name>` for a missing one, then one staging file per type and
   `number --append` for each. Move the old loose reports with `archive`, then rewrite each link it lists.
   Links inside archived reports are left as they are.
5. **Prove** with `lint` (clean), the project's doc tests if it has them, and the writing checker:
   `python3 ~/.claude/skills/writing-standard/scripts/check_writing.py [--product <name>] <folder>/*.md`, with the product
   the profile names. HARD and CUT findings are fixed by rewording; a tool's own name (the Dart analyzer) is
   kept and allowed with `<!-- writing-ok: analyzer -->` on the line after the frontmatter. LOOK findings may
   stay. Then set the README's `swept:` to today.
6. **Report:** rows per backlog and severity (`stats`), sources read, sources helpers did not read, tickets
   cited, any secret or personal data seen in a source (path only, so it can be cleaned).

## Sweep

1. Fetch the repos, `lint`, `scan <root> --group` (sources since the last sweep), and
   `stale <folder> --base origin/<base>` (rows whose code moved under them).
2. **Delete the done and the obsolete.** Judge every `recheck` row from `stale`, every row citing no file whose
   area the base branch's log or the decisions file touched since the last sweep, and every row a source names,
   by `references/sources.md`, "Judging a row". A fix merged: delete the row. The issue no longer exists
   because the screen, flow or rule was redesigned, removed or decided against: delete it as obsolete. The
   issue survives in a new form: rewrite the row against today's code, keeping its ID. Each deletion goes in the
   summary with the commit, pull request, ticket or decision behind it, so the person can object. Never mark a
   row fixed: a done row is a deleted row.
3. **Recheck the rest** that the sweep's sources touch: still happening, wrong type (move it, keeping its ID
   only if the prefix stays the same; otherwise a new ID and a line in the summary), severity changed, two rows
   that are one issue (merge into the older).
4. **Add the new.** Stage each new source's open issues with `?` IDs and `number --append` them. A text report
   worth keeping goes into `archive/` with `archive`, and the row cites it there. A bug hunt run stays in
   `tmp/keep/`: its rows cite `bug-hunt:<topic>#BUG-NNN`, and `mark-run` closes it (`sources.md`, "Bug hunt
   runs").
5. Set the README's `swept:` date, `lint`, writing checker as in Build, and report: added, deleted (with the
   reason each), moved, rows left Unchecked, sources read and not read.

## Check

Read-only: nothing in the folder changes.

1. Fetch the repos, then `stale <folder> --base origin/<base>`.
2. Judge the `recheck` rows, and the rows citing no file whose area changed, by `references/sources.md`,
   "Judging a row". Read the commits `stale` lists and the cited code at the base head.
3. Report one verdict per row judged, with its evidence (commit, file and line, decision): **obsolete**
   (delete), **fixed** (delete), **partly** (rewrite: say what is left), **rewrite** (the issue is still
   there in a new form) or **still open**. Rows left `unchanged` need no reading. A Sweep applies the
   verdicts once the person agrees.

## Add

Find the right file by the routing rule, stage the row with a `?` ID and `number --append` it (or take
`next-id` and write it by hand, updating `updated:`). No scan, no sweep.

## Rules that never bend

- **Outstanding only.** No Fixed, Done, Closed or Resolved rows, no strike-through, no "fixed in" notes.
  History lives in plans, commits, pull requests and tickets.
- **Never cite `tmp/`.** The scratch folder is cleaned without warning. Copy the detail into the row, or move
  the report into `archive/` and cite that path. Screenshots go into `archive/` beside their report, only when
  the row needs them.
- **IDs are never reused**, so a plan or commit that cites `FN-012` keeps pointing at one issue. Use `next-id`.
- **Organiser only.** Read code, git, pull requests, tickets and reports. Never start the app, run tests,
  sign in anywhere, write to a database or edit product code. When a row can be judged only by running
  something, leave it Unchecked with what to run.
- **Internal.** The folder stays in the workspace. Never copy a row into a product repo, a client page or a
  ticket unless the person asks, and never security rows.
- **No personal data.** Names of club or school members, emails, phone numbers and payment identifiers never
  go in a row: use the role and a record id.
- **Wording** follows `~/.claude/skills/writing-standard/SKILL.md` (read the file; the Skill tool cannot
  load it); run its checker before finishing.
- **Committing** follows the project's rules (a workspace whose history belongs to the person: leave it
  uncommitted and ask). Stage only the issues folder and the files whose links you rewrote, never other
  changes in the tree.
