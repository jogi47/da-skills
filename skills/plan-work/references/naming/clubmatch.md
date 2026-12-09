# Plan names: Clubmatch

Covers `clubmatch-workspace/docs/implementation-plans/` and the plans folders of its product repos
(`clubmatch-backend`, `clubmatch-app`, `clubmatch-user-frontend`, `clubmatch-admin-frontend`,
`Clubmatch-webiste`, `clubmatch-cicd`). The rule for every project is in [../naming.md](../naming.md); this
file adds the shape.

## Pattern

- Workspace plans: `clubmatch-<ticket>-<what changes>-plan.md`, or `clubmatch-<what changes>-plan.md`
  with no ticket. An index over several plans is `clubmatch-<topic>-overview.md`.
- Product repo plans: `ado-<ticket>-<what changes>-plan.md`, or `<area>-<what changes>-plan.md` with no
  ticket. No `clubmatch-` prefix: the repo already says it.

## Examples

- `clubmatch-28670-invite-not-found-plan.md` (workspace)
- `ado-25886-gender-change-from-other-plan.md` (`clubmatch-backend`)

## What enforces it

- doc-tidy's `name_prefix` in the workspace's `docs/doc-tidy/config.json` strips `clubmatch-` to find a
  plan's topic, so workspace plans keep the prefix.
- No test checks the names yet.
