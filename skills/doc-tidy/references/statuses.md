# Statuses, archive triggers and evidence

## The line

`Status: <word>, <date>, <evidence>` within the first 30 lines, for example:

```
Status: merged-dev, 27 Oct 2026, backend #103, portal #210
Status: superseded, 4 Nov 2026, by clubmatch-new-flow-plan.md
```

`**Status:**` and list-item forms are read too; `apply` writes the plain form.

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
