# Project profiles

The skill is project independent. A profile holds what one project's pass needs to know that the skill cannot find
out cheaply or reliably: where the rule masters are and how they reach each repo, how instruction changes may land,
which agents work there, what looks wrong but is so by design, and checks that only this project needs. A profile
wins over the skill's defaults where they differ, and never over the project's own rule files.

Pass 1 step 1 picks the profile whose "Applies to" line names the root's folder in backticks (`inventory` reports
the same match in its `profile` field). Facts about behaviour (where agents start, which hosts work here) are claims
that step 4 confirms against the history. With no profile, follow the skill as written; this is the project's first
pass, and pass 2 step 5 creates its profile. With one, that step corrects and extends it, with the date each new fact
was seen.

To create a profile, copy the headings below into `references/projects/<project>.md` and list it here. Leave out a
heading with nothing to say, add one the project needs. Keep secrets, credentials, personal data and client detail
out: a profile names files, commands and facts about how agents are set up, nothing more.

```markdown
# <Project> profile

Applies to: `<workspace folder>`, `<repo folder>`

## Layout
## Rule sources and how they reach each repo
## READMEs and docs
## Changing instruction files here
## Agents that work here
## History options
## By design: do not propose
## Project checks
## Tools and servers to route
## Past passes
```

## Profiles

- [clubmatch.md](clubmatch.md): ClubMatch, the `clubmatch-workspace` workspace and its six repos.
- [inspection-worx.md](inspection-worx.md): Inspection Worx (Veridate), the `inspection-worx-space` workspace with
  the backend and frontend repos.
- [erik.md](erik.md): ERIK, the `erik-workspace` workspace with the `erik-platform` repository inside it.
