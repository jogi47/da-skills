# Plan names: Clubmatch

Covers `clubmatch-workspace/docs/implementation-plans/`, which holds every Clubmatch plan: the product repos
keep none. The rule for every project is in [../naming.md](../naming.md); this file adds the shape.

## Folders

The top of the folder holds only folders, each with its own `archive/`:

- `cross-repo/`: a product change in two or more repos.
- `workspace/`: our own tooling, hooks, rules, skills and process.
- One folder per repo, named for it (`clubmatch-backend/`, `clubmatch-app/`, `clubmatch-user-frontend/`,
  `clubmatch-admin-frontend/`, `Clubmatch-webiste/`, `clubmatch-cicd/`): a change in that repo alone.

## Pattern

- In `cross-repo/` and `workspace/`: `clubmatch-<ticket>-<what changes>-plan.md`, or
  `clubmatch-<what changes>-plan.md` with no ticket. An index over several plans is
  `clubmatch-<topic>-overview.md`.
- In a repo folder: `ado-<ticket>-<what changes>-plan.md`, or `<area>-<what changes>-plan.md` with no ticket. No
  `clubmatch-` prefix: the folder already says it. Plans written before this rule keep their `clubmatch-` names.

## Examples

- `cross-repo/clubmatch-28670-invite-not-found-plan.md`
- `workspace/clubmatch-doc-tidy-plan.md`
- `clubmatch-backend/ado-25886-gender-change-from-other-plan.md`

## What enforces it

- doc-tidy's `name_prefix` in the workspace's `docs/doc-tidy/config.json` strips `clubmatch-` to find a
  plan's topic, so workspace plans keep the prefix.
- No test checks the names yet.
