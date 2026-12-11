# ClubMatch portal profile

Product words for the report: "admin console" for platform staff, "portal" for club staff and members,
never "admin portal".

## Identify

- agent-test project `clubmatch`, browser component `portal`.

## Structured console rows

None known. Run step 3 to check, and add the prefix here if one turns up.

## Locators

No naming convention recorded yet. Run step 3 and add it here.

## Caller stacks

Requests go through a shared wrapper (`commonRequest`). `initiator.callerFrame` skips it and names
the real call site, for example `clubMetricRequest` rather than `commonRequest`.

## Joins to the backend

The backend returns no `X-Request-Id`, and the portal sends no `traceparent`. Only rung 4 (method,
path and time window, with `callerFrame`) is available; say so in the report. The backend side:
`~/.claude/skills/read-backend-trace/SKILL.md` with `references/projects/clubmatch.md`.
