# Triage file

`scan` writes a skeleton at `<out_dir>/<date>-<scope>-triage.md`. You edit it, the person approves rows, `apply` reads it.

```
| ok | # | File | Action | Value | Evidence | Confidence |
|---|---|---|---|---|---|---|
| y | 1 | docs/implementation-plans/x-plan.md | status | done, 12 Oct 2026, backend #103 | PR merged to main 12 Oct | high |
| y | 2 | docs/implementation-plans/x-plan.md | archive |  | done, 47 days quiet | high |
|   | 3 | docs/readme-docs/guide.md | flag | subject-changed | src/app.js changed 20 Nov | - |
```

- **ok**: `y` (or `yes`, `x`) approves the row. `n` (or `no`) declines it: `apply` records it in
  `docs/doc-tidy/decisions.json` and `scan` does not propose it again until the doc's content changes. A blank row is
  skipped and counted as undecided, so it comes back on the next run.
- **File**: project-relative path, as the scan wrote it.
- **Action** and **Value**:
  - `status`: Value is `word, date, evidence` (for example `done, 26 Oct 2026, backend #78`); the word must be in the
    set. `apply` writes it to the frontmatter as `status`, `updated` (ISO date) and quoted `evidence`.
  - `archive`: moves the file to `archive/` beside it.
  - `move`: Value is the destination path.
  - `delete`: Value names the identical file it duplicates, or is empty for an empty file. Anything else is refused.
  - `reviewed`: an explainer read against the code and still right. Value is the date, or empty for today; `apply`
    writes it to the frontmatter as `reviewed`, and `subject-changed` then ignores code changed before it.
  - `flag`, `keep`: no change; a note for the person or for a by-hand edit. Two flags need a decision rather than a
    note: `named in code` (fix the references and archive, or decline) and `status names more than one state`
    (write one status row).
  - `edit`: a text change to an explainer, described in Value from checked facts. `apply` skips it; the agent makes it
    by hand once the row is approved.
- **Evidence**, **Confidence**: for the person deciding; `apply` ignores them.

`apply` runs status rows first, then moves and archives, then deletes, so a status change and an archive of the same
file work in one run. A `|` inside a cell must be written as `/`.

Below the table, list the by-hand edits the run needs (index lines for moved explainers, facts to fix) so they are not
forgotten after `apply`.
