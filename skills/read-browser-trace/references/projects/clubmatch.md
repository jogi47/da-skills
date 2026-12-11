# ClubMatch portal profile

Product words for the report: "admin console" for platform staff, "portal" for club staff and members,
never "admin portal".

## Identify

- agent-test project `clubmatch`, browser component `portal`.

## Structured console rows

None of the portal's own. A `[bugsnag]` row is the error reporter's start-up line, not app state.

## Locators

The sign-in form's fields have ids (`#email`, `#password`), so its locators use `strategy: "id"`. The
portal's source uses `data-testid` in many components; record the convention here once a recording
shows it.

## Caller stacks

Requests go through a shared wrapper (`commonRequest`). `initiator.callerFrame` skips it and names
the real call site, for example `clubMetricRequest` rather than `commonRequest`.

## Joins to the backend

The backend returns no `X-Request-Id`, and the portal's own code sends no `traceparent`.

- **agent-test recording:** rung 2 is exact. The traced browser adds a fresh `traceparent` to each
  call to the session's API (cross-origin, with no extra preflight), and the backend adopts it. Check
  `withTraceId` in step 3: it should equal the number of API calls.
- **Chrome extension recording:** only rung 4 (method, path and time window, with `callerFrame`).
  Say so in the report.

The backend side: `~/.claude/skills/read-backend-trace/SKILL.md` with `references/projects/clubmatch.md`.
