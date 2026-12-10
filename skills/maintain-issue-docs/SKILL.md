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
| Backlogs exist and follow the format | **Sweep**: add the new, delete the done, recheck the rest |
| "Add this issue" in the middle of other work | **Add**: one row, by the format, with `next-id` |

## The script

`scripts/issue_docs.py`, Python 3 standard library and `git`. Run it with `python3 -I <this skill>/scripts/issue_docs.py`.
It prints, it never edits a backlog and never runs a git write.

| Command | Does |
|---|---|
| `scan <root>` | Lists candidate sources newer than the folder's last sweep: bug hunt runs (`bugs.json`), reports and notes under `tmp/`, plans with open items, files in the issues folder that are not backlogs. Prints path, date, kind and how many issue-like lines each holds. `--all` ignores the last sweep date |
| `lint <folder>` | Checks every backlog: frontmatter, required columns, ID prefix matches the file, IDs unique and never reused (from git history), status in the set, no "fixed" or "done" rows, no `tmp/` paths in any row, every backlog listed in the README |
| `next-id <folder> <PREFIX>` | The next free number for a prefix, counting every ID the folder's git history has ever held |
| `stats <folder>` | Rows per file, severity and status, for the summary |
| `init <folder> --profile <name>` | Writes the README and empty backlog files from the profile's types. Refuses to overwrite an existing file |

After changing the script, run its tests from this skill's folder: `python3 -m unittest discover -s tests`.

## Build

1. **Read the profile** and the project's rule files on where docs live, then run `scan <root> --all`.
2. **Gather** every open issue from every source `scan` lists and from `references/sources.md`'s manual list
   (session notes and memory, plans' open questions, ticket backlogs the profile names). Large projects: split
   the sources between read-only helpers, each returning draft rows in the format, then merge them yourself.
3. **Judge each draft row** by reading, as `references/sources.md` describes: still happens in the code at the
   base branch head, already fixed (drop it), a duplicate (merge, keeping every source), or not checkable from
   code (keep it as Unchecked and say why). Record the commit each repo was read at.
4. **File** each row under its type by the routing rule in the README, severity by the scale, next ID in order.
5. **Write** the folder: `init` for a missing folder, then fill the backlogs. Move the old loose reports into
   `archive/` with `git mv` and rewrite every link to them. The README's rules come from the template; adjust
   only the profile's local rules (who decides, where decisions are recorded).
6. **Prove** with `lint` (clean), the project's doc tests if it has them, a PII scan (no member names, emails,
   phones or payment ids in any row), and the writing-standard checker on every file.

## Sweep

1. `lint`, then `scan <root>` (sources since the last sweep).
2. **Delete the done.** For each row, check the evidence it cites: the PR or commit it names merged to the base
   branch, the file and line it names changed, the ticket closed. When the fix is merged, delete the row. When
   the code no longer shows the issue but nothing cites a fix, delete it and say why in the summary. Never mark
   a row fixed: a done row is a deleted row.
3. **Recheck the rest** that the sweep's sources touch: still happening, wrong type (move it, keeping its ID
   only if the prefix stays the same; otherwise a new ID and a line in the summary), severity changed, two rows
   that are one issue (merge into the older).
4. **Add the new.** Each new source's open issues become rows, with their detail copied in. A report worth
   keeping goes into `archive/` and the row cites it there.
5. Update every changed file's `updated:` date and the README's `swept:` date, `lint`, and report: added,
   deleted (with the reason each), moved, rows left Unchecked, sources read.

## Add

Find the right file by the routing rule, take `next-id`, write the row by the format, update `updated:`. No
scan, no sweep.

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
- **Wording** follows the `writing-standard` skill; run its checker before finishing.
- **Committing** follows the project's rules (a workspace whose history belongs to the person: leave it
  uncommitted and ask).
