# Inspection Worx (Veridate) profile

Applies to: the `inspection-worx-space` workspace, and the `inspection-worx-be` and `inspection-worx-fe` repos inside it. Facts checked on 5 December 2026.

## Repos and stacks

- `inspection-worx-be`: .NET with xUnit v3. Unit tests in `tests/InspectionWorx.Business.Tests`.
- `inspection-worx-fe`: `apps/web` (React, Vitest, fast-check), `apps/mobile` (Flutter, `flutter_test`) and `e2e` (Playwright). The Playwright suite is not a unit suite; leave it out unless asked.
- `Inspection%20Worx` is an empty legacy repo. Ignore it.

Run the audit with `--root` set to the workspace folder so both repos are found in one inventory.

## Rules to read first

The workspace `CLAUDE.md`, then the repo rule files in the workspace's `.claude/rules/`: the repo's own (`inspection-worx-be.md`, `inspection-worx-fe.md`) and the one for the folder audited (for example `inspection-worx-fe-web.md` for `apps/web`). Nothing for agents sits inside the product repos. The web rules say how unit tests wait and where property tests go; judge tests against them.

## Running the suites

- Web: `npm --prefix inspection-worx-fe/apps/web test` (runs `vitest run --project unit`). Change only the reporter and output path for the audit runs.
- Unit suites need no dev server or database. Never start one for the audit.
- Run the three repeated runs one suite after another, never in parallel, and do not add stress loops: the owner asks first before heavy load on their machine.

## Property tests

- Existing: 4 files and 14 tests in `apps/web`, named `*.property.test.ts` beside the module they test. None in the backend or the mobile app.
- Seed: fixed suite-wide in `apps/web/src/test/setup.ts`. When `TF_BUILD` is set (Azure Pipelines) or `FC_SEED` is given, `fc.configureGlobal({ seed })` runs; locally the seed stays random. Do not mark these tests unseeded. `FC_SEED=<seed>` replays a failure.
- Exploring with varying seeds: only local runs. No scheduled CI job runs the properties with varying seeds. Report this once.

## Mutation testing

No mutation tool is installed in either repo. Proposing StrykerJS or Stryker.NET belongs in the clean-up plan, and any run on the owner's machine is limited to the files under test and asked for first.

## Where output goes

- Scratch output: the workspace's `tmp/skills/test-audit/<date>/` (the default `--out` when `--root` is the workspace).
- The finished report is an internal record: it goes in the workspace's `docs/issues-info-docs/`, never in a product repo, because the client has access to those repos.
- Clean-up plans follow the workspace's plan placement rules (every plan in the workspace's `docs/implementation-plans/`, one repo's plan in that repo's folder there).

## Traps

- The product repos are ignored by the workspace's git, so a clean `git status` in the workspace says nothing about them. Use `git -C <repo>` for history checks.
- Each Bash call starts in the workspace folder: name the repo in every command (`npm --prefix`, `git -C`) rather than relying on `cd`.
