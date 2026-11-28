# Statuses, archive triggers and evidence

## Where it lives: frontmatter

YAML frontmatter at the very top of the doc, like a skill's `SKILL.md`, so an agent reads it from the first lines or
greps `^status:`:

```
---
status: merged-dev
updated: 2026-10-27
evidence: "backend #103, portal #210"
---
# The plan's title
```

- `status`: one word from the set below.
- `updated`: the date the status was last set, `YYYY-MM-DD`.
- `evidence`: free text, always double-quoted (a bare `#` would start a YAML comment). A `superseded` doc names the
  replacing file here, for example `"by clubmatch-new-flow-plan.md"`.

Other frontmatter keys are kept when `apply` rewrites the block.

The older form, a `Status: <word>, <date>, <evidence>` line in the first 30 lines of the body (also `**Status:**` and
list items), is still read, so nothing breaks mid-migration, but `check` reports it. `doc_tidy.py migrate [scope]` moves
every body line whose word is in the set into frontmatter; a word outside the set is left for a triage row. In a
triage, a status value is still written `word, date, evidence`; `apply` turns it into the three keys.

When `apply` or `migrate` writes the frontmatter, it retires the body line. A one-line status is removed. One that
wraps onto the next line usually holds the approval record, so it stays in the body relabelled `Approval note:` rather
than losing its first line and leaving the rest dangling.

Quiet days are counted from the doc's last content change. A commit that only sets or retires a status (frontmatter
`status`, `updated` and `evidence`, a body `Status:` line, its `Approval note:` relabel) does not count, so recording
a status does not restart the clock for archiving or staleness.

## The set

| Word | Meaning | Scan proposes |
|---|---|---|
| `draft` | written, not approved | flag when quiet 30 days |
| `approved` | approved, not started | flag when quiet 30 days |
| `in-progress` | being built | flag when quiet 30 days |
| `built` | built, not merged | flag when quiet 30 days |
| `merged-dev` | merged to the development branch | nothing: stays live until it reaches staging and production |
| `on-stag` | merged to staging | nothing |
| `done` | released to production, or a finished one-off | archive after 14 quiet days |
| `parked` | stopped on purpose, may return | never touched |
| `superseded` | replaced; must name the replacing doc | archive after 14 quiet days |
| `dropped` | not pursued | archive after 14 quiet days |
| `open` | audits only: findings still open | never touched |

An audit is `done` when every finding is fixed or ticketed.

Free-text statuses written before the set are mapped to a suggestion (`not pursued` to `dropped`, `on hold` to
`parked`, `merged to dev` to `merged-dev`, and so on). A suggestion is a lead with medium confidence; read the plan
before accepting it.

## Evidence, strongest first

1. PR numbers and commit SHAs the doc already cites: check each with `gh pr view` or `git show`.
2. Pull requests found by `scan --gh` (topic words searched in every repo).
3. Commits and branches found by `scan --git` (`git log --all --grep`, branch names).
4. The doc's own Review section (`Ran`, `Left open`).

Confidence: **high** when a cited or found PR is merged to the branch the status names; **medium** when commits match
but no PR confirms the branch; **low** when only the doc's own words support it. Low confidence becomes a `flag` row
with the question, never a status.
