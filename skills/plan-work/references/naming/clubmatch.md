# Plan names: Clubmatch

Covers `clubmatch-workspace/docs/implementation-plans/`, which holds every Clubmatch plan: the product repos
keep none. The rule for every project is in [../naming.md](../naming.md); this file adds the shape.

## Pattern

- Cross-repo plans, at the top of the folder: `clubmatch-<ticket>-<what changes>-plan.md`, or
  `clubmatch-<what changes>-plan.md` with no ticket. An index over several plans is
  `clubmatch-<topic>-overview.md`.
- One repo's plans, in a folder named for the repo (`clubmatch-backend/`, `clubmatch-app/`,
  `clubmatch-user-frontend/`, `clubmatch-admin-frontend/`, `Clubmatch-webiste/`, `clubmatch-cicd/`):
  `ado-<ticket>-<what changes>-plan.md`, or `<area>-<what changes>-plan.md` with no ticket. No `clubmatch-`
  prefix: the folder already says it.

## Examples

- `clubmatch-28670-invite-not-found-plan.md` (cross-repo)
- `clubmatch-backend/ado-25886-gender-change-from-other-plan.md` (one repo)

## What enforces it

- doc-tidy's `name_prefix` in the workspace's `docs/doc-tidy/config.json` strips `clubmatch-` to find a
  plan's topic, so workspace plans keep the prefix.
- No test checks the names yet.
