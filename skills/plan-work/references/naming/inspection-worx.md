# Plan names: Inspection Worx (Veridate)

Covers `inspection-worx-space/docs/implementation-plans/`, which holds every Inspection Worx plan: the product repos
(`inspection-worx-be`, `inspection-worx-fe`) keep none. The rule for every project is in [../naming.md](../naming.md);
this file adds the shape.

## Folders

The top of the folder holds only folders, each with its own `archive/`:

- `cross-repo/`: a product change in both repos.
- `workspace/`: our own tooling, hooks, rules, skills and process.
- `inspection-worx-be/`: a backend change alone.
- `inspection-worx-fe/`: a frontend change alone (web, mobile or e2e, in any combination).

## Pattern

- In `cross-repo/` and `workspace/`: `veridate-<ticket>-<what changes>-plan.md`, or `veridate-<what changes>-plan.md`
  with no ticket. An index over several plans is `veridate-<topic>-overview.md`.
- In a repo folder: `ado-<ticket>-<what changes>-plan.md`, or `<area>-<what changes>-plan.md` with no ticket. No
  `veridate-` prefix: the folder already says it.
- Plans written before this rule keep their names, including the older `YYYY-MM-DD-...` plans in
  `inspection-worx-fe/`.

## Examples

- `cross-repo/veridate-27711-operator-lines-plan.md`
- `workspace/veridate-plans-in-workspace-plan.md`
- `inspection-worx-be/infra-drift-visibility-plan.md`

## What enforces it

- doc-tidy's `name_prefix` in the workspace's `docs/doc-tidy/config.json` strips `veridate-` to find a
  plan's topic, so cross-repo and workspace plans keep the prefix.
- The product repos' commit hook (`repo-rules/git-hooks/check.py`) refuses a file under their own
  `docs/implementation-plans/`.
- No test checks the names yet.
