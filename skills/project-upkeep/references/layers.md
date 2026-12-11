# Layers and what counts as a gap

Check the layers in this order: a gap in an early layer often explains one in a later layer, and the row goes where
the fix goes. The delta decides which layers need reading: a layer whose trigger files did not change only gets the
helper's mechanical checks.

| Layer | Read it when the delta touches | A gap looks like | Prefix and Repo |
|---|---|---|---|
| Seed tool | entities, migrations, roles, states, the seed folder | a role, state or record type the changed code reads that no seed module makes; a feature map step marked "not seeded" or "unreachable: needs ..." | TL, the seed tool's repo |
| Verification tool | routes, controllers, guards, access or state rules, the scenarios folder | a route added or changed in the delta that no kept scenario reaches (the ledger's pending list, the impact command); a scenario naming a removed route, unless it checks that the route now answers 404 | TL, the tool's repo |
| Kept scenarios in CI | the scenarios folder, the CI pipeline file | a kept scenario that the CI job, the full verify or the affected-scenario selection never runs | TL |
| Backend skill | the CLI's commands, flags, profiles | a command, flag or profile the skill names that the tool no longer has; a command the tool gained that the skill should name | TL, `.` |
| Run skill | the launch config, ports, scripts the run skill cites | a launch entry, port or helper the skill names that is gone, or one it should name | TL, `.` |
| Feature map | routes, screens, seed modules, entry source files | an item not owned by an entry and not listed as unmapped; an entry whose files changed after its `verified` date (the map check's warnings) when the change alters what the entry says | TL, `.` |
| Product skill | screens, sign-in, navigation labels | a launch, sign-in or navigation step the skill gives that the change broke | TL, `.` |
| agent-test | the seed tool, the launch config, services, env keys, roles | the project's profile (`skills/test-session/projects/<name>.md`) or integration (`integrations/<name>/`) names a seed profile, role, credential key, target, service or env key that moved, or lacks a new one | TL, `agent-test` |
| agent-dev | repositories, base branches, workspace skills | the project file (`projects/<name>.json`) is missing, loads a skill that no longer exists, or names a repository or checkout that moved | TL, `agent-dev` |
| Product code | any product file in the delta | a bug, a race, an access or tenancy gap, a decision the code contradicts | FN, UX, SEC or TD per the routing table; security wins. A trap a later change will fall into is not a row: name it in the report for trap-hunt's register |
| Optional layers | the `covers` paths of an `upkeep.layers` entry | what that entry's `look_for` says | the entry's prefix |

## Severity

- **High:** money, sign-in or permissions, deletion, data shared across schools, clubs or customers; or a gap that
  stops agents testing a whole area (a missing agent-test or agent-dev profile, a run skill that starts nothing).
- **Medium:** one feature's route, screen or state with no seed data, scenario or map entry.
- **Low:** a wording or path drift an agent can work round.

## Keys

A key is `<kind>:<thing>`, stable across passes and free of dates and commit hashes, so `stage` recognises a gap it
logged before: `scenario-missing:POST /api/audits/:id/submit`, `map-unmapped:/schools/:id/documents`,
`seed-missing:audit-state-cancelled`, `agent-test-profile-role:trust_admin`, `product:apps/api/src/audits/submit.ts`.

## What is not a gap

- A route whose only call checks a refusal (a 404 for another school's record).
- A map entry whose files changed in a way that does not alter its routes, labels, steps or rules (a refactor, a test).
- Something already in the backlog under another wording: leave it and say so in the report.
- An item that is on another branch and not yet merged into the branch the workspace sits on.
