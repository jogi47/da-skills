# Plan names: ERIK

Covers `docs/implementation-plans/` in the ERIK workspace repo (`~/tappable-repos/erik-workspace`). The rule for every project is in
[../naming.md](../naming.md); this file adds the shape.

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
  number at the end, and a name already used in `archive/`.
- doc-tidy proposes renames from the `vague_name_words` list in `docs/doc-tidy/config.json`.
