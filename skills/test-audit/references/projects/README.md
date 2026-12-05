# Project profiles

The skill itself is project independent. A profile holds what one project's audit needs to know that the skill cannot discover cheaply or reliably: where the rules and tests live, how its suites run, how its property tests are seeded, which tools it has, where the report goes and the traps earlier audits hit. A profile wins over the skill's defaults where they differ, and never over the project's own rule files.

At step 1, look for a profile whose name or "Applies to" line matches the project. With none, follow the skill as written and discover these facts; this is the project's first audit, and step 9 creates its profile at the end. With one, step 9 corrects and extends it, with the date you saw each new fact.

To create a profile, start from the headings below in `references/projects/<project>.md` and list it here. The headings are a starting point, not a form: add the ones this project needs, and leave out any with nothing to say. Keep secrets, credentials, personal data and client detail out: a profile names files, commands and facts about the test setup, nothing more.

```markdown
# <Project> profile

Applies to: <root folder or repo names an agent will see>

## Repos and stacks
## Rules to read first
## Running the suites
## Property tests
## Mutation testing
## Where output goes
## Traps
```

## Profiles

- [inspection-worx.md](inspection-worx.md): Inspection Worx (Veridate), the `inspection-worx-space` workspace with the backend and frontend repos.
