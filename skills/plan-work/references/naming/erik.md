# Plan names: ERIK

Covers `docs/implementation-plans/` in the ERIK workspace repo (`~/tappable-repos/erik-workspace`). The rule for every project is in
[../naming.md](../naming.md); this file adds the shape.

## Folder

A plan goes in `erik-platform/` when its work lands in the product repo (its own tooling, such as `pnpm ex` and
`pnpm gate`, included) and in `workspace/` when it changes only the workspace (rules, project skills, hooks,
plans, the feature map). Each folder has its own `archive/`; never at the plans root.

## Pattern

`<area>-<what changes>[-<ticket>].md`, with no `-plan` suffix.

- Area: a feature map entry name (the files in `docs/feature-map/features`: `audit-review`,
  `juniper-admin`, `sign-in` and the rest), or one of `ai`, `arch`, `verify`, `test`, `seed`, `aws`,
  `docs` for work outside the product's features.

## Examples

- `submission-upload-bugs-29028-to-29033.md`
- `results-missing-file-scores-zero.md`

## What enforces it

- `node --test scripts/plans.test.mjs` in the workspace refuses vague first or second words, a bare letter or
  number at the end, a plan outside the two folders, and a name used twice in any folder or `archive/`.
- doc-tidy proposes renames from the `vague_name_words` list in `docs/doc-tidy/config.json`.
