# ClubMatch player app profile

Product words for the report: "admin console" for platform staff, "portal" for club staff and members,
never "admin portal". Name the mobile app as the project's glossary does.

## Identify

- agent-test project `clubmatch`, mobile component `player`.

## HTTP client and network coverage

Not recorded yet. Check `network.omission` and the app's code for its HTTP client; traffic from a
native SDK does not appear. Add what you find here.

## Logging

Not recorded yet. Note here how the app logs once a recording shows it.

## Backend join

The ClubMatch backend returns no `X-Request-Id`, so expect `backendJoin.state: heuristic` and join by
method, path and time window only. Say so in the report. (Browser recordings of the portal join
exactly through `traceparent`; the mobile capture only observes and adds no header.) The backend side:
`~/.claude/skills/read-backend-trace/SKILL.md` with its `references/projects/clubmatch.md`.
