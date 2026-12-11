# InspectionWorx web portal profile

Product words for the report: "the web portal" and "the mobile app", each named in full every time.

## Identify

- agent-test project `inspectionworx`, browser component `web`.
- Console rows prefixed `[veridate:…]`.

## Structured console rows

The web portal frontend writes `[veridate:api]`, `[veridate:auth]`, `[veridate:route]` and
`[veridate:store]` rows. The `[veridate:api]` row carries the backend's `requestId` (and a `traceId`
where the portal has one). These rows may appear only from a dev server, not a built bundle: confirm
with step 3.

## Locators

Test ids follow `<feature>-<element>-<role>`, for example
`[data-testid="report-centre-reset-filters-button"]`. A brittle locator here points at a control
that is missing its test id.

## Joins to the backend

- The API returns `X-Request-Id` (format `<connection id>:<counter>`, for example `0HN…:0001`), so
  rung 1 is exact when `correlation.xRequestId` is set.
- Most recordings made with the extension have a null `correlation` block. Then use rung 3: the
  `[veridate:api]` row's `requestId` is still the backend's id. Match the row to the call by URL,
  method and timestamp first.
- In an agent-test recording, rung 2 is exact as well: the traced browser sends a fresh `traceparent`
  on each call to the session's API and ASP.NET Core adopts it, so `correlation.traceId` matches the
  backend recording's span `traceId`. On the 11 December 2026 recording all 7 portal calls to the
  API joined on both `xRequestId` and `traceId`.
- Outside agent-test, a `traceId`, where present, joins to Application Insights (`app-insights-kql`
  skill in inspection-worx-space).
- The backend side: `~/.claude/skills/read-backend-trace/SKILL.md` with `references/projects/inspection-worx.md`.
