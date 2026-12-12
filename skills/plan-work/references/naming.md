# Naming a plan file

This file and the project files in [naming/](naming/) are the one source of truth for plan file names.
Project rule files and plan READMEs point here instead of keeping their own copy. A project's checks (a
docs test, the doc-tidy config) may enforce part of the rule, but the rule is written only here.

Read this file, then the project's own file in `naming/`, chosen by the folder you are working in.

## The rule for every project

1. Lower case, words joined by hyphens, ending `.md`.
2. Say what the plan changes, so the name still means something months later:
   `audit-review-summary-and-membership-races`, not `sweep-c`.
3. Put the ticket number in when the work has one (an Azure DevOps ticket or a numbered bug). For a group
   of tickets, give the range: `29028-to-29033`.
4. No word that only makes sense this week as the first or second word: `sweep`, `bugfix`, `bugs`, `fix`,
   `fixes`, `misc`, `wip`, `followup`, `tweaks`, `cleanup`, `round`, `part`, `batch`.
5. No bare letter or number at the end (`-a`, `-2`). A second piece of work on the same subject says how it
   differs.
6. No date and no person's name. The date lives in the front matter, and git keeps the history.
7. Never reuse a name, including one in the folder's `archive/`. Before saving, list the plans folder and
   its `archive/`; if the name is taken, make it more specific.
8. Existing plans keep their names. Rename one only through a doc-tidy triage row, which updates the links
   to it.

## Projects

| Project | Folders | File |
|---|---|---|
| ERIK | `erik-workspace` and `erik-platform` inside it | [naming/erik.md](naming/erik.md) |
| Clubmatch | `clubmatch-workspace` and its product repos | [naming/clubmatch.md](naming/clubmatch.md) |
| Inspection Worx (Veridate) | `inspection-worx-space` and its product repos | [naming/inspection-worx.md](naming/inspection-worx.md) |

A project with no file uses `<area>-<what changes>.md`, with the area first (a feature or module name) so
plans for one area sort together.

## Adding a project

Add `naming/<project>.md` with the folders it covers, the name pattern, two real examples and what
enforces it; add a row to the table above; and point the project's rule file or plan README at this file.
