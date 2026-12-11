# Backlog format

## Folder

```
docs/issues-info-docs/
  README.md                     rules, the list of backlogs, last sweep date
  functional-issues-backlog.md  FN-
  ux-issues-backlog.md          UX-
  security-issues-backlog.md    SEC-
  environment-issues-backlog.md ENV-
  tooling-issues-backlog.md     TL-
  tech-debt-backlog.md          TD-
  archive/                      reports the rows came from, kept for detail and history
```

A project uses only the types its profile lists. A new type (performance, for example) gets its own file and
prefix and a row in the README's table, in the same change as its first row.

## Routing: which file

Security wins over every other type. Then file it where the fix lives:

| The fix changes | File |
|---|---|
| What the system calculates, stores, sends or refuses; a missing rule or check; a race | functional |
| What is shown or how it is laid out; wording, phone width, large text, a confusing step | UX |
| Who can see or do what; a sign-in weakness; a leaked or shared secret | security |
| A setting, schedule, account, pipeline or data gap in a shared environment, not code | environment |
| The team's own tools: test helpers, CI, seed data, scripts, agent rules and hooks | tooling |
| Code that works today but should change: an old library, a kept workaround, untranslated text | tech debt |

## Backlog file

```markdown
---
status: open
updated: YYYY-MM-DD
evidence: "Living backlog: rows are added when found and deleted when fixed"
---
# <Type> issues backlog

<One line on what goes here.> How to add, work on and close an item: [README.md](README.md).

| ID | Sev | Area | Repo | Finding | Fix wanted | Status | Checked | Source |
|---|---|---|---|---|---|---|---|---|
| FN-001 | High | ... | backend | ... | ... | Open | backend `007e350a9`, 10 Dec | ... |
```

The frontmatter keeps doc-tidy and plan-status checks quiet; `updated` changes whenever a row does.

Required columns, in any order: **ID**, **Sev** (or Severity), **Finding**, **Status**. The profile names the
rest. Common ones:

- **Area:** the feature, in the project glossary's words.
- **Repo:** where the fix goes, or `none` for a setting.
- **Finding:** what happens, for which role, on which screen, route or job, with `file:line` and how to see it
  again. Enough detail that the row stands alone after every report is deleted.
- **Fix wanted:** the fix, or the decision needed and from whom.
- **Checked:** what the row was last judged against: a commit per repo and a date, or `not checkable from code:
  <what to run>`.
- **Source:** where it came from: an archived report (`archive/<file>`), a bug hunt run by name
  (`bug-hunt:<topic>#BUG-003`, see `sources.md`), a plan, a ticket number, or "session <date>, <topic>". Never a
  `tmp/` path.

A pipe inside a cell is written `\|`. One row is one issue: a category with several places is one row listing
them, unless they need different fixes.

## Severity

- **High:** loses money or work, does something the person did not mean, cannot be undone, or exposes data.
- **Medium:** slows people down, misleads, or looks inconsistent.
- **Low:** polish.

## Status

| Status | Means |
|---|---|
| Open | Ready to work on |
| Blocked | Waiting on a decision or another party; the row says whose |
| Partly | Some is done; the row says what is left |
| Unchecked | Written from a report and not yet confirmed against the current code or environment |
| Parked | A fix plan exists and the person chose not to build it yet; the row names the plan |

There is no Fixed. A fixed issue is a deleted row.

## README template

```markdown
---
status: open
updated: YYYY-MM-DD
swept: YYYY-MM-DD
evidence: "Rules for the living backlogs in this folder"
---
# <Project> known issues

This folder holds open issues only: defects, gaps and settings problems in <surfaces> that still need work or a
decision. It is the one place to look before starting work in an area, and the one place to park an issue you
find but are not fixing now.

It is not a guide to how the code works (<explainer folder>), not a record of how something was built
(<plans folder>), and not a ticket system: a row may point at its ticket number.

## The backlogs

| File | What goes in it | ID prefix |
|---|---|---|
| ... one row per type the profile lists ... |

<Routing rule, from the table above, in prose.>

## How to manage an item

- **Add:** a new row at the bottom of the right table, with the next free number for that prefix. Numbers are
  never reused.
- **Each row says:** <the profile's columns, one line each>.
- **Severity:** <the scale>.
- **Status:** <the status table>.
- **Fixed:** delete the row in the same change as the fix, or as soon as the fix is merged to the base branch.
- **Decided not to fix:** delete the row and record the decision in <where the profile says>.
- **Found in a session:** any issue you see and do not fix gets a row before the session ends. Say where you
  saw it and how to see it again.

## Picking up work

Start with High, then Medium. Before fixing, check the finding still happens. Treat a bug as a category:
search for the same problem elsewhere and add any you find here.

## The archive

`archive/` holds the reports these rows came from. Every issue still open in them has a row in a backlog, so
do not work from the archive directly. A new report goes into `archive/` once its open items are copied in.
```
