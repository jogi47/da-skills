# Plan names: Inspection Worx (Veridate)

Covers `inspection-worx-space/docs/implementation-plans/` and the plans folders of its product repos
(`inspection-worx-be`, `inspection-worx-fe`, the tracers). The rule for every project is in
[../naming.md](../naming.md); this file adds the shape.

## Pattern

- Workspace plans: `veridate-<ticket>-<what changes>-plan.md`, or `veridate-<what changes>-plan.md` with
  no ticket. An index over several plans is `veridate-<topic>-overview.md`.
- Product repo plans: `ado-<ticket>-<what changes>-plan.md`, or `<area>-<what changes>-plan.md` with no
  ticket.
- `inspection-worx-fe` has older plans named `YYYY-MM-DD-...`. They keep their names; new ones follow
  this pattern with no date.

## Examples

- `veridate-27711-operator-lines-plan.md` (workspace)
- `infra-drift-visibility-plan.md` (`inspection-worx-be`)

## What enforces it

- doc-tidy's `name_prefix` in the workspace's `docs/doc-tidy/config.json` strips `veridate-` to find a
  plan's topic, so workspace plans keep the prefix.
- No test checks the names yet.
